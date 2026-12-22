"""
Neo4j GraphStore 实现（neo4j 官方 Python 驱动，异步）

语义约定：
- 实体 upsert 按名称/别名进行去重、字段合并；merge_entities 关系/关联重定向；
- 画布三查询（note_graph/doc_graph/overview)返回统一的GraphView 形状；
- 类型表惰性种入（merge on name+is_system）)
- WIKI 双链只存单向（a->b)，查询用无向匹配，画布不在呈现正反两条变；
- 实体-来源关联落为（Note|Doc）-[:MENTIONS {mention_count,context_json}] -> (Entity) 边，
  context 以 JSON 格式存储，Neo4j列表属性只能是标量
- Chunk 级MENTIONS 与来源级 MENTIONS 同名不同端点（Chunk -> Entity）

驱动由 neo4j_client.get_neo4j_driver() 提供，store 自身无状态，可安全并发复用，线程安全。
"""

import json
import re
import uuid

from app.graph.schemas.graph import (
    ChunkHit,
    Entity,
    EntityIn,
    EntityNoteLink,
    EntityType,
    GraphEdge,
    GraphNode,
    GraphView,
    Relation,
    RelationIn,
    TypeIn
)
from app.graph.storage.graph_store import GraphStore

from app.graph.storage.neo4j_client import get_neo4j_driver

_SYSTEM_TYPES = (("person", "人物"), ("tech", "技术/工具"), ("concept", "概念"),
                 ("org", "组织"), ("place", "地点"), ("project", "项目"), ("event", "事件"))

SEED_TYPE_COLORS = {"person": "#E4572E", "tech": "#1F6C9F", "concept": "#2A9D8F",
                    "org": "#E9C46A", "place": "#9B5DE5", "project": "#F4A261", "event": "#D90429"}

# Lucene 查询语法保留字符，全文检索前剔除，避免被当作语法解析报错

_LUCENE_SPECIALS = re.compile(r'[+\-!(){}\[\]^"~*?:\\/]')

def _to_entity(node)->Entity:
    """Neo4j 节点属性 -> Entity 模型"""
    return Entity(
        id=node["id"],
        user_id=node["user_id"],
        name=node["name"],
        display_name=node.get("display_name") or node["name"],
        type_id=node.get("type_id"),
        description=node.get("description"),
        aliases=list(node.get("aliases", [])),
        confidence=node.get("confidence") or 0.0,
        source_note_ids=list(node.get("source_note_ids", [])),
    )
def _to_type(node)->EntityType:
    """Neo4j 节点属性 -> EntityType 模型"""
    return EntityType(
        id=node["id"],
        user_id=node["user_id"],
        name=node["name"],
        display_name=node.get("display_name") or node["name"],
        is_system=bool(node.get("is_system")),
        color=node.get("color") or "#888888",icon=node.get("icon"),
    )
def _union(a:list|None,b:list|None)->list:
    """列表去重并集（保序），容忍None ———— 重复抽取的 aliases/source_note_ids 合并语义。  """
    return list(dict.fromkeys(list(a or []) + list(b or [])))


class Neo4jGraphStore(GraphStore):
    """无状态的 Neo4j 图存储实现，session 参数仅为兼容工厂签名（get_graph_store(session）),不使用。"""
    def __init__(self, session):
        self.session = session

    async def _run(self,query:str,params:dict|None=None):
        """执行单条查询并取回全部 records (连接池、重试由驱动托管)"""
        driver = get_neo4j_driver()
        result = await driver.execute_query(query, params or {})
        return list(result.records)

    async def _tx(self,*steps:tuple[str,dict])->None:
        """单事务执行多条语句（保证清理/重定向类多部操作的原子性）"""
        driver = get_neo4j_driver()
        async def work(tx):
            for query,params in steps:
                res = await tx.run(query,params)
                await res.consume()

        async with driver.session() as session:
            await session.execute_write(work)
    async def upsert_entity(self,user_id:str,entity:EntityIn)->Entity:
        """按名称去重 upsert: 精确命名或别名命中则并入（列表并集、confidence 取max）,否则新建。"""
        rows = await self._run(
            "MATCH (e:Entity) WHERE e.user_id = $user_id AND e.name = $name RETURN e LIMIT 1",
            {"user_id":user_id,"name":entity.name}
        )
        if not rows:
            """别名可能命中"""
            rows = await self._run(
                "MATCH (e:Entity) WHERE e.user_id = $user_id AND $name IN coalesce(e.aliases,[]) RETURN e LIMIT 1",
                {"user_id":user_id,"name":entity.name}

            )
        if rows:
            node = rows[0]['e']
            merged = {
                "id":node["id"],
                "user_id":node["user_id"],
                "name":node["name"],
                "display_name":entity.display_name or node.get("display_name") or node["name"],
                "type_id":entity.type_id or node.get("type_id"),
                "description":entity.description or node.get("description"),
                "aliases":_union(entity.aliases,node.get("aliases")),
                "confidence":max(entity.confidence,node.get("confidence",0.0)),
                "source_note_ids":_union(entity.source_note_ids,node.get("source_note_ids")),
            }
            await  self._run(
                "MATCH (e:Entity {id:$id,user_id:$user_id}) "
                "SET e.display_name = $display_name, e.type_id = $type_id, "
                "e.description = $description, e.aliases = $aliases, "
                "e.confidence = $confidence, e.source_note_ids = $source_note_ids",
                merged

            )
            return Entity(**merged)
        created = {
            "id":str(uuid.uuid4()),
            "display_name":entity.display_name or entity.name,
            "user_id":user_id,
            "name":entity.name,
            "type_id":entity.type_id,
            "description":entity.description,
            "aliases":entity.aliases,
            "confidence":entity.confidence,
            "source_note_ids":entity.source_note_ids,
        }
        await self._run(
            "CREATE (e:Entity {id:$id, display_name:$display_name, user_id:$user_id, name:$name, "
            "aliases:$aliases, confidence:$confidence, source_note_ids:$source_note_ids, "
            "type_id:$type_id, description:$description})",
            created
        )
        return Entity(**created)

    async def update_entity(self,user_id:str,entity_id:str,entity:EntityIn)->Entity|None:
        """按 id 定位整体更新（支持改名），与upsert 的按名去重语义无关；实体不存在时返回 None。

        目标名与其它实体冲突抛出 ValueError(user_id,name)。
        """
        rows = await self._run(
            "MATCH (e:Entity) where e.user_id =$user_id AND e.id = $entity_id RETURN e LIMIT 1",
            {"user_id":user_id,"entity_id":entity_id}

        )
        if not rows:
            return None

        conflict = await self._run(
            "MATCH (e:Entity) where e.user_id =$user_id AND e.name = $name and e.id<>$entity_id RETURN e LIMIT 1",
            {"user_id":user_id,"name":entity.name,"entity_id":entity_id}

        )
        if conflict:
            raise ValueError(f"Entity {entity_id} name {entity.name} conflict with other entity")

        await self._run(
            "MATCH (e:Entity) WHERE e.id=$eid AND e.user_id=$uid "
            "SET e.name=$name, e.display_name=$display_name, e.type_id=$type_id, "
            "e.description=$description, e.aliases=$aliases, e.confidence=$confidence, "
            "e.source_note_ids=$source_note_ids",
            {"eid": entity_id, "uid": user_id, "name": entity.name,
             "display_name": entity.display_name or entity.name, "type_id": entity.type_id,
             "description": entity.description, "aliases": entity.aliases,
             "confidence": entity.confidence, "source_note_ids": entity.source_note_ids},
        )
        return await self.get_entity(user_id,entity_id)

    async def get_entity(self,user_id:str,entity_id:str)->Entity|None:
        """按 id 获取实体，不存在则返回 None。"""
        rows = await self._run(
            "MATCH (e:Entity) where e.user_id =$user_id AND e.id = $entity_id RETURN e LIMIT 1",
            {"user_id":user_id,"entity_id":entity_id}
        )
        return _to_entity(rows[0]["e"]) if rows else None


    async def search_entities(self,user_id:str,query:str,limit:int)->list[Entity]:
        """名称/展示名大小写无关的包含匹配（图谱检索候选词匹配、搜索框联想共用）"""
        rows = await self._run(
            "MATCH (e:Entity) WHERE e.user_id = $user_id AND ("
            "toLower(e.name) CONTAINS toLower($query) OR "
            "toLower(e.display_name) CONTAINS toLower($query)"
            ") RETURN e LIMIT $limit",
            {"user_id":user_id,"query":query,"limit":limit}
        )
        return [_to_entity(row["e"]) for row in rows]


    async def delete_entity(self,user_id:str,entity_id:str)->None:
        """按 id 删除实体，不存在则无效果。"""
        await self._run(
            "MATCH (e:Entity) where e.user_id =$user_id AND e.id = $entity_id DELETE RETURN e",
            {"user_id":user_id,"entity_id":entity_id}
        )

    async def merge_entities(self,user_id:str,target_id:str,source_id:str)->Entity:
        """合并两个实体；source的关系与两级MENTIONS 重定向到target 后删除source（单事务），属性合并"""
        rows = await self._run(
            "MATCH (t:Entity) where t.user_id = $user_id AND t.id = $target_id "
            "OPTIONAL MATCH (s:Entity) where s.user_id = $user_id AND s.id = $source_id "
            "RETURN t,s",
            {"user_id":user_id,"target_id":target_id,"source_id":source_id}
        )
        if not rows or rows[0]['s'] is None:
            raise ValueError(f"合并实体失败：目标实体 {target_id} 不存在或源实体 {source_id} 不存在")

        target_node = rows[0]['t']
        source_node = rows[0]['s']

        await self._tx(
            #出边重定向
            (
                "MATCH (s:Entity {id:$sid}) -[r:RELATES_TO]->(o:Entity)"
                "MATCH (t:Entity {id:$tid}))"
                "CREATE (t) - [r2:RELATES_TO]->(o)] SET r2=properties(r),r2.id = randomUUID(),r2.source_id = $tid",
                {"sid":source_id,"tid":target_id}
            ),
            #入边重定向
            (
                "MATCH (o:Entity)-[r:RELATES_TO]->(s:Entity {id:$sid})"
                "MATCH (t:Entity {id:$tid}))"
                "CREATE (o)-[r:RELATES_TO]->(t) SET r=properties(r),r.id = randomUUID()",
                {"sid":source_id,"tid":target_id}
            ),
            #Mentions 重定向
            (
                "MATCH (src:Note|src:Doc)-[r:MENTIONS]->(s:Entity {id:$sid})"
                "MATCH (t:Entity {id:$tid}))"
                "CREATE (src)-[r:MENTIONS]->(t) SET r=properties(r),r.id = randomUUID()",
                {"sid":source_id,"tid":target_id}
            ),
            #Chunk级MENTIONS 重定向
            (
                "MATCH (c:Chunk) -[r:MENTIONS]->(s:Entity {id:$sid})"
                "MATCH (t:Entity {id:$tid}))"
                "CREATE (c)-[r:MENTIONS]->(t)",
                {"sid":source_id,"tid":target_id}
            ),
            #删除source实体
            (
              "MATCH (s:Entity {id:$sid}) DELETE RETURN s",
              {"sid":source_id}
            )
        )

        merged_aliases = _union(source_node['aliases'],target_node['aliases'])
        merged_confidence = max(source_node.get('confidence',0.0),target_node.get('confidence',0.0))
        merged_description = target_node.get('description') or target_node.get('description')
        await self._run(
            "MATCH (t:Entity {id : $tid}) SET t.aliases = $merged_aliases, t.confidence = $merged_confidence, t.description = $merged_description",
            {"merged_aliases":merged_aliases,"merged_confidence":merged_confidence,"merged_description":merged_description,"tid":target_id}
        )

        return await self.get_entity(user_id,target_id)

    async def create_relation(self,user_id:str,rel:RelationIn)->Relation:
        """在两个实体间新建 RELATES_TO 关系(properties 序列化为 JSON 字符串)
        任一段实体不存在抛出 ValueError（防止幽灵关系）
        """
        rows = await self._run(
            "MATCH (a:Entity {id:$source_id,user_id:$user_id}),(b:Entity {id:$target_id,user_id:$user_id})"
            "RETURN a.id as a,b.id as b limit 1",
            {"user_id":user_id,"source_id":rel.source_id,"target_id":rel.target_id}
        )
        if not rows:
            raise ValueError(f"创建关系失败：源实体 {rel.source_id} 或目标实体 {rel.target_id} 不存在")
        rid=str(rows[0]['a']['id'])
        await self._run(
            "MATCH (a:Entity {id:$source_id,user_id:$user_id}),(b:Entity {id:$target_id,user_id:$user_id})"
            "CREATE (a)-[r:RELATES_TO {id:$rid,user_id:$user_id,relation_type:$relation_type,confidence:$confidence,source_id:$source_id,target_id:$target_id"
            "properties:$properties}]->(b)",
            {"rid":rid,"user_id":user_id,"relation_type":rel.relation_type,"confidence":rel.confidence,"source_id":rel.source_id,"target_id":rel.target_id,"properties":json.dumps(rel.properties or {},ensure_ascii=False)}

        )
        return Relation(
            id=rid,
            user_id=user_id,
            relation_type=rel.relation_type,
            confidence=rel.confidence,
            source_id=rel.source_id,
            target_id=rel.target_id,
            properties=rel.properties or {},
        )

    async def delete_relation(self,user_id:str,relation_id:str):
        """删除一个 RELATES_TO 关系"""
        await self._run(
            "MATCH ()-[r:RELATES_TO {id:$relation_id,user_id:$user_id}]->() DELETE r",
            {"user_id":user_id,"relation_id":relation_id}
        )

    async def get_neighbors(self,user_id:str,entity_id:str,depth)->GraphView:
        """RELATED_TO 逐层BFS 取实体的邻近实体（depth 限制 1~3），实体扩散探索用"""
        depth = max(1,min(3,depth))
        ids = {entity_id}
        frontier = set()
        edges :dict[str,dict]={}
        for _ in range(depth):
            rows = await self._run(
                "MATCH (e:Entity-(r:RELATES_TO))-(n:Entity)"
                "where e.user_id = $user_id and e.id in $ids and n.user_id = $user_id"
                "RETURN r.id as id,r.relation_type as relation_type,"
                "startNode(r).id as startNode,endNode(r).id as target,n.id as nid",
                {"user_id":user_id,"ids":list(frontier)}
            )
            nxt = set()
            for row in rows:
                edges[row['id']] = row
                if row['nid'] not in ids:
                    nxt.add(row['nid'])
            frontier=nxt
            ids |= nxt
        entity_rows = await self._run(
            "MATCH (e:Entity) where e.user_id = $user_id and e.id in $ids RETURN e",
            {"user_id":user_id,"ids":list(ids)}
        )
        nodes = [
            GraphNode(
                id=n['e']['id'],
                label=n['e']['display_name'] or n['e']['name'],
                node_type="entity",
                entity_type_id=n['e']['entity_type_id']
            ) for n in entity_rows
        ]
        return GraphView(
            nodes=nodes,
            edges=[
                GraphEdge(
                    id=e['id'],
                    source=e['startNode'],
                    target=e['target'],
                    kind="relation",
                    relation_type=e['relation_type'],
                )for e in edges.values()
            ]
        )

    async def get_entity_sources(self,user_id:str,entity_id:str)->list[EntityNoteLink]:
        """反查实体的来源关联（Note/Doc -> MENTIONs）,context JSON还原成list[dict]"""
        rows = await self._run(
            "MATCH (src)-[m:MENTIONS]->(e:Entity {id:$eid,user_id:$user_id}) "
            "WHERE src.user_id = $user_id AND (src:Note OR src:Doc) "
            "RETURN src.id as source_id,labels(src) as labels,"
            "src.title as title,src.filename as filename,"
            "m.mention_count as mention_count,m.context as context_json",
            {"user_id":user_id,"eid":entity_id}
        )
        links = []
        for row in rows:
            is_doc = "Doc" in (row["labels"] or [])
            context = []
            try:
                context = json.loads(row["context_json"] or "[]")
            except (TypeError,ValueError):
                pass

            links.append(
                EntityNoteLink(
                    entity_id=entity_id,note_id=row["source_id"],
                    source_type='doc' if is_doc else 'note',
                    source_name=row["filename"] if is_doc else row["title"],
                    mention_count=row["mention_count"] or 0,context=context
                )

            )
        return links

    async def get_entity_notes(self,user_id:str,entity_id:str)->list[EntityNoteLink]:
        """实现 GraphStore 接口：获取提及实体的笔记/文档。"""
        return await self.get_entity_sources(user_id,entity_id)

    async def get_note_graph(self,user_id:str,note_id:str):
        """笔记子图：双链相邻笔记+它们MENTIONS 的实体+实体间 RELATED_TO 关系"""
        #双链边（无向匹配）+笔记节点集合
        wiki_rows = await self._run(
            "MATCH (n1:Note)-[w:WIKI]-(n2:Note)"
            "where n1.user_id = $user_id and n2.user_id = $user_id and (n1.id=$nid or n2.id=$nid)"
            "RETURN w.id as id,w.kind as kind,startNode(w).id as source,endNode(w).id as target,"
            "n1.id as n1id,n2.id as n2id,n1.title as n1title,n2.title as n2title",
            {"user_id":user_id,"nid":note_id}
        )
        note_ids ={note_id}
        note_titles :dict[str,dict]={}
        for row in wiki_rows:
            note_ids.update( (row['n1id'],row['n2id']) )
            note_titles.update( {row['n1id']:row['n1title'],row['n2id']:row['n2title']} )

        #相关联的笔记节点 -> 来源及 MENTIONS -> 实体
        mention_rows = await self._run(
            "MATCH (src:Note)-[m:MENTIONS]->(e:Entity)"
            "where src.user_id = $user_id and src.id in $note_ids and e.user_id = $user_id"
            "RETURN m.id as id,src.id as source,e.id as target,e.name as ename,"
            "e.display_name as edisplay,e.type_id as etype",
            {"user_id":user_id,"note_ids":list(note_ids)}
        )
        entity_ids = list({row['target'] for row in mention_rows}) # 去重
        rel_rows = []
        if entity_ids:
            rel_rows = await self._run(
                "MATCH (a:Entity)-[r:RELATES_TO]->(b:Entity)"
                "where a.user_id = $user_id and b.user_id = $user_id and (a.id in $entity_ids or b.id in $entity_ids)"
                "return r.id as id,r.relation_type as relation_type,"
                "startNode(r).id as source,endNode(r).id as target",
                {"user_id":user_id,"entity_ids":entity_ids}
            )

        nodes = [GraphNode(
            id=nid,
            label=note_titles.get(nid) or "笔记" ,
            node_type="note",
        ) for nid in note_ids]
        nodes +=[GraphNode(
            id = row["target"],
            label = row["edisplay"] or row["ename"],
            node_type = "entity",
            entity_type_id=row["etype"]
        )for row in mention_rows]
        #按id 去重实体节点
        seen:set[str] = set()
        nodes = [n for n in nodes if not(n.id in seen or seen.add(n.id))]
        edges = [GraphEdge(id=row['id'],source=row['source'],target=row['target'],kind=row['kind']) for row in wiki_rows]
        edges +=[GraphEdge(
            id=row['id'],
            source=row['source'],
            target=row['target'],
            kind="relation",
            relation_type=row['relation_type'],
        )for row in rel_rows]

        return GraphView(
            nodes=nodes,
            edges=edges,
        )
    async def get_overview(self,user_id:str,type_ids:list[str]|None,limit:int)->GraphView:
        """总览子图；实体（可以按类型过滤/限量）+实体关系+笔记/文档提及边+WIKI 双链，画布首页用。"""
        entity_filter = "and e.type_id in $type_ids" if type_ids else ""
        entity_rows = await self._run(
            f"MATCH (e:Entity) where e.user_id = $user_id {entity_filter} return e limit $limit",
            {"user_id":user_id,"limit":limit,"type_ids":type_ids} # 限制实体类型
        )
        entities = [r["e"] for r in entity_rows]
        eids = [e['id'] for e in entities]

        rel_rows,note_mention_rows,wiki_rows,docs,doc_mention_rows = [],[],[],[],[]
        if eids:
            rel_rows = await self._run(
                "MATCH (e:Entity)-[r:RELATES_TO]->(b:Entity)"
                "where e.user_id = $user_id and b.user_id = $user_id and (e.id in $ids or b.id in $ids)"
                "RETURN r.id as id,r.relation_type as relation_type,"
                "startNode(r).id as source,endNode(r).id as target",
                {"user_id":user_id,"ids":eids}
            )
            note_mention_rows = await self._run(
                "MATCH (src:Note)-[m:MENTIONS]->(e:Entity)"
                "where e.user_id = $user_id and src.user_id = $user_id and (e.id in $ids)"
                "RETURN m.id as id,src.id as source,src.title as title,e.id as target,"
                "e.display_name as edisplay,e.type_id as etype",
                {"user_id":user_id,"ids":eids}

            )

            doc_mention_rows = await self._run(
                "MATCH (src:Doc)-[m:MENTIONS]->(e:Entity)"
                "where e.user_id = $user_id and src.user_id = $user_id and (e.id in $ids)"
                "RETURN m.id as id,src.id as source,e.id as target,"
                "e.display_name as edisplay,e.type_id as etype",
                {"user_id":user_id,"ids":eids}
            )
        note_ids = {row["source"] for row in note_mention_rows}
        if note_ids:
            #wiki 边另一端可能时不含实体关联的笔记（仅被双链引用）--补齐笔记节点
            wiki_rows = await self._run(
                "MATCH (n1:Note)-[w:WIKI]->(n2:Note)"
                "where n1.user_id = $user_id and n2.user_id = $user_id and (n1.id in $ids or n2.id in $ids)"
                "RETURN w.id as id,startNode(w).id as source,endNode(w).id as target,"
                "n1.id as n1id,n2.id as n2id,n1.title as n1title,n2.title as n2title",
                {"user_id":user_id,"ids":list(note_ids)}
            )
            note_ids |= {row["n1id"] for row in wiki_rows} | {row["n2id"] for row in wiki_rows}
        docs =await (self._run(
            "MATCH (d:Doc) where d.user_id = $user_id return d ",{"user_id":user_id}
        ))

        note_titles:dict[str,str]={}
        for row in note_mention_rows:
            note_titles[row["source"]] = row["title"]

        for row in wiki_rows:
            note_titles.update({row["n1id"]:row["n1title"],row["n2id"]:row["n2title"]})

        nodes = [GraphNode(
            id=e['id'],
            label=e['display_name'] or e['name'],
            node_type="entity",entity_type_id=e.get('type_id')
        ) for e in entities]

        nodes += [GraphNode(
            id=nid,
            label=note_titles.get(nid) or "笔记",
            node_type="note",
        ) for nid in note_ids]

        nodes += [GraphNode(
            id=d['id'],
            label=d.get("filename") or "文档",
            node_type="doc",
        ) for d in (r['d'] for r in docs)]

        edges = [GraphEdge(
            id=r['id'],
            source=r['source'],
            target=r['target'],
            kind="relation",
            relation_type=r['relation_type'],
        ) for r in rel_rows]

        edges += [GraphEdge(
            id=m['id'],
            source=m['source'],target=m['target'],kind="relation",relation_type="提及"
        ) for m in note_mention_rows+doc_mention_rows]

        edges += [GraphEdge(
            id=w['id'],source=w['source'],target=w['target'],kind=w['kind'],
        ) for w in wiki_rows]

        return GraphView(nodes=nodes, edges=edges)

    async def list_types(self,user_id:str)->list[EntityType]:
        """用户可见类型的列表；系统预制类型在此惰性种入（首次调用自动补齐）"""
        # 惰性种入系统预置列表（MERGE 键包含 is_system,不会误用用户名类型）
        await self._run(
            "UNWIND $rows as row MERGE (t:EntityType {name:row.name,is_system:true}) "
            "ON CREATE SET t.id = randomUUID(),t.display_name = row.display_name,t.color = row.color",
            {"rows":[{"name":name,"display_name":disp,"color":name} for name,disp in _SYSTEM_TYPES]}
        )
        rows = await self._run(
            "MATCH (t:EntityType) where t.user_id = $user_id or t.user_id is NULL return t",
            {"user_id":user_id}
        )
        return [_to_type(r['t']) for r in rows]

    async def get_doc_graph(self,user_id:str,doc_id:str)->GraphView:
        """文档子图：文档节点+其它MENTIONS 实体+实体间 RELATES_TO。"""
        doc_rows = await self._run(
            "MATCH (d:Doc) WHERE d.id = $did and d.user_id = $user_id return d limit 1",
            {"user_id":user_id,"did":doc_id}
        )
        mention_rows = await self._run(
            "MATCH (src:Doc)-[m:MENTIONS]->(e:Entity) "
            "WHERE src.id = $did and e.user_id = $user_id and src.user_id = $user_id "
            "RETURN m.id as id,src.id as source,e.id as target,e.name as ename,"
            "e.display_name as edisplay,e.type_id as etype",
            {"user_id":user_id,"did":doc_id}
        )
        entity_ids = {row["target"] for row in mention_rows}
        rel_rows = []
        if entity_ids:
            rel_rows = await self._run(
                "MATCH (a:Entity)-[r:RELATES_TO]->(b:Entity) "
                "WHERE a.user_id = $user_id and b.user_id = $user_id "
                "AND a.id in $ids and b.id in $ids "
                "RETURN r.id as id,r.relation_type as relation_type,"
                "startNode(r).id as source,endNode(r).id as target",
                {"user_id":user_id,"ids":list(entity_ids)}
            )
        filename = doc_rows[0]['d'].get("filename") if doc_rows else None
        nodes = [GraphNode(
            id=doc_id,
            label=filename or "文档",
            node_type="doc",
        )]
        nodes+= [
            GraphNode(
                id=row['target'],label=row['edisplay'] or row['ename'],
                node_type="entity",entity_type_id=row.get('etype')
            ) for row in mention_rows
        ]
        edges = [GraphEdge(
            id=row['id'],source=row['source'],target=row['target'],kind="relation",relation_type="提及"
        ) for row in mention_rows]
        edges += [GraphEdge(
            id=row['id'],source=row['source'],target=row['target'],kind="relation",relation_type=row['relation_type'],
        ) for row in rel_rows]
        return GraphView(nodes=nodes, edges=edges)

    async def upsert_type(self, user_id: str, type_in: TypeIn) -> EntityType:
        """按照（user_id,name）MERGE 类型；已存在则更新展示属性，不存在则新建。"""
        rows = await self._run(
            "MERGE (t:EntityType {name:$name,user_id:$user_id})"
            "ON CREATE SET t.id = randomUUID(),t.display_name = $display_name,t.color = $color,t.is_system = false,t.icon = $icon"
            "ON MATCH SET t.display_name = $display_name,t.color = $color,t.icon = $icon"
            "RETURN t",
            {"name":type_in.name,"user_id":user_id,"display_name":type_in.display_name,"color":type_in.color,"icon":type_in.icon}
        )
        return _to_type(rows[0]['t'])
    async def delete_type(self,user_id:str,type_id:str)->None:
        # 实体 type_id 置空降级未分类（SET NULL 即删除属性），不级联删实体
        await self._tx(
            ("MATCH (e:Entity) where e.user_id = $user_id and e.type_id = $type_id set e.type_id = NULL",
            {"user_id":user_id,"type_id":type_id}),
            ("DELETE (t:EntityType) where t.id = $id and t.user_id = $user_id detach DELETE t",
             {"id":type_id,"user_id":user_id}),
        )

    async def source_entity_candidates(self,user_id:str,source_type:str,source_id:str)->list[str]:
        """莫来源此前关联的实体 id(source_note_ids 成员)——重抽后收缩引用的候选集。"""
        rows = await  self._run(
            "MATCH (e:Entity) where e.user_id = $user_id and $sid in coalesce(e.source_note_ids,[]) "
                "RETURN collect(DISTINCT e.id) AS ids",
            {"user_id":user_id,"sid":source_id}
        )
        return list(rows[0]['ids'] or []) if rows else []

    async def ensure_source_node(self,user_id:str,source_type:str,source_id:str,title:str)->None:
        """确保来源节点存在，若不存在则创建。

        Merge 键含user_id；文档 source_id 是内容的md5值（其他来源根据source类型）
        """
        if source_type =="doc":
            await self._run(
                "MERGE (d:Doc {id:$source_id,user_id:$user_id}) "
                "ON CREATE SET d.created_at = timestamp() "
                "SET d.filename = $title",
                {"source_id":source_id,"title":title,"user_id":user_id}
            )
        else:
            await self._run(
                "MERGE (n:Note {id:$source_id,user_id:$user_id}) "
                "SET n.title = $title",
                {"source_id":source_id,"title":title,"user_id":user_id}
            )

    async def upsert_chunks(self,user_id:str,source_type:str,source_id:str,source_name:str
                           ,chunks:list[dict])->None:
        """批量写入来源Chunk;业务键为 （user_id,来源类型：来源ID：序号），MERGE 保证重复抽取幂等覆盖。
        文档 source_id 是md5跨用户可重复。
        """
        rows = []
        for chunk in chunks:
            rows.append(
                {
                    "id":f"{source_type}:{source_id}:{chunk['chunk_index']}",
                    "user_id":user_id,"kind":source_type,"source_id":source_id,
                    "source_name":source_name,"chunk_index":chunk['chunk_index'],
                    "text":chunk['text'],"embedding":chunk.get('embedding'),"page":chunk.get('page'),
                    "image":chunk.get('image_paths')
                }
            )
        if not rows:
            return
        await self._run(
            "UNWIND $rows AS row "
            "MERGE (c:Chunk {id:row.id,user_id:row.user_id}) "
            "SET c.kind=row.kind, c.source_id=row.source_id, "
            "c.source_name=row.source_name, c.chunk_index=row.chunk_index, "
            "c.text=row.text, c.embedding=row.embedding, "
            "c.page=row.page, c.image_paths=row.image",
            {"rows":rows}
        )
    async def delete_chunks_by_source(self,user_id:str,source_type:str,source_id:str)->None:
        """删除来源所有Chunk"""
        await self._run(
            "MATCH (c:Chunk) where c.source_id = $source_id and c.user_id = $user_id and c.kind = $kind detach DELETE c",
            {"source_id":source_id,"kind":source_type,"user_id":user_id}
        )

    async def set_source_mentions(self, user_id: str, source_type: str, source_id: str,
                                  links: list[dict]) -> None:
        """links :[{"entity_id,mention_count,context(list[dict])}];先清后插放同一事务（防中途失败）"""

        rows = [{
            "entity_id":link["entity_id"],"mention_count":link.get("mention_count",0),
            "context":json.dumps(link.get("context",[]),ensure_ascii=False),
        } for link in links]

        await self._tx(
            (
                "MATCH (src) where (src:Note or src:Doc) and src.id =$sid and src.user_id = $user_id "
                "MATCH (src)-[m:MENTIONS]->() DELETE m",
                {"sid":source_id,"user_id":user_id}
            ),
            (
                "UNWIND $rows AS row "
                "MATCH (src) WHERE (src:Note OR src:Doc) AND src.id=$sid AND src.user_id=$user_id "
                "MATCH (e:Entity {id:row.entity_id,user_id:$user_id}) "
                "CREATE (src)-[:MENTIONS {id:randomUUID(),mention_count:row.mention_count,context:row.context}]->(e)",
                {"sid":source_id,"user_id":user_id,"rows":rows}
            )
        )
    async def set_chunk_mentions(self,user_id:str,source_type:str,source_id:str,
                                 links:list[dict])->None:
        """links:[entity_id,chunk_indexes}]；先请清空再插放"""
        rows = [
            {
                "entity_id":link["entity_id"],
                "chunk_ids":[f"{source_type}:{source_id}:{idx}" for idx in link.get("chunk_ids",[])],
            } for link in links
        ]
        rows = [row for row in rows if row["chunk_ids"]]
        await self._tx(
            (
                "MATCH (c:Chunk {user_id:$user_id,kind:$kind,source_id:$source_id})-[m:MENTIONS]->() DELETE m",
                {"user_id":user_id,"kind":source_type,"source_id":source_id}
            ),
            (
                "UNWIND $rows AS row "
                "MATCH (c:Chunk) WHERE c.id IN row.chunk_ids AND c.user_id=$user_id "
                "MATCH (e:Entity {id:row.entity_id,user_id:$user_id}) "
                "CREATE (c)-[:MENTIONS]->(e)",
                {"rows":rows,"user_id":user_id}
            )
            )
    async def set_relations_from_source(self, user_id: str, source_type: str, source_id: str,
                                        rels: list[dict]) -> None:
        """按来源溯源替换 RELATES_TO；先删该来源此前建的边再插入本轮关系"""
        await self._run(
            "MATCH ()-[r:RELATES_TO]->() "
            "where r.user_id=$user_id and r.source_id=$source_id and r.source_type=$source_type delete r",
            {"user_id":user_id,"source_id":source_id,"source_type":source_type}
        )
        if not rels:
            return
        rows =[
            {
                "source_id":rel["source_id"],"target_id":rel["target_id"],"relation_type":rel["relation_type"],
                "confidence":rel.get("confidence",0.7)
            } for rel in rels
        ]
        await self._run(
            "UNWIND $rows AS row "
            "MATCH (a:Entity {id:row.source_id,user_id:$user_id}), "
            "(b:Entity {id:row.target_id,user_id:$user_id}) "
            "MERGE (a)-[r:RELATES_TO {source_id:$source_id, "
            "source_type:$source_type,relation_type:row.relation_type}]->(b) "
            "SET r.id=coalesce(r.id,randomUUID()), r.user_id=$user_id, "
            "r.confidence=row.confidence",
            {"rows":rows,"user_id":user_id,"source_id":source_id,"source_type":source_type}
        )
    async def set_note_wiki_edges(self, user_id: str, note_id: str, links: list[dict]) -> None:
        """先清理本笔记全部出边再插入
        目标笔记的 Neo4j 节点可能尚未被其自身抽取建出（回填并发乱序/先链接后创建），
        故按链接标题就地 MERGE 补建目标节点，不依赖处理顺序。
        links 每项：{target_note_id, target_title?, kind?}——target_title 须已通过
        MySQL 笔记标题校验（双链只指向真实存在的笔记）。
        """
        await self._run(
            "MATCH (:Note {id:$note_id,user_id:$user_id})-[w:WIKI]->() delete w",
            {"user_id":user_id,"note_id":note_id}
        )
        if not links:
            return
        rows = [{"target_note_id":link["target_note_id"],"target_title":link.get("target_title",""),"kind":link.get("kind","wiki")} for link in links]
        await self._run(
            "UNWIND $rows as row"
            "MATCH (n:Note {id:$note_id,user_id:$user_id})"
            "MERGE (t:Note {id:row.target_note_id})"
            "ON CREATE SET t.user_id = $user_id,t.title = $target_title"
            "CREATE (n)-[:WIKI {id:randomUUID(),kind:row.kind,source_note_id:$note_id,"
            "target_note_id:row.target_note_id}]->(t)",
            {"rows":rows,"user_id":user_id,"note_id":note_id}
        )
    async def search_chunks(self, user_id: str, query_embedding: list[float] | None,
                            text_query: str | None, kinds: list[str] | None, limit: int) -> list[ChunkHit]:
        """Chunk 混合检索：向量+全文两路各取 2×limit 候选，RRF(k=60)融合排序取top limit
        embedding 为None（query向量化失败）时退化为纯全文检索；score 返回RRF融合分，
        原始两路分数放在metadata 供前端展示。
        """
        limit = max(1,limit)
        pool = limit*2
        kind_filter = "(size($kinds) = 0 OR node.kind IN $kinds)"
        rrf:dict[str,float] = {}
        raw_scores:dict[str,dict] = {}

        if query_embedding:
            rows = await self._run(
                "CALL db.index.vector.queryNodes('chunk_embedding_index', $k, $embedding) "
                "YIELD node, score "
                f"WHERE node.user_id = $user_id AND {kind_filter} "
                "RETURN node.id AS id, score",
                {"k":pool,"embedding":query_embedding,"user_id":user_id,"kinds":kinds or []}
            )
            for rank, row in enumerate(rows, start=1):
                rrf[row["id"]] = rrf.get(row["id"],0.0)+1.0/(60+rank) # RRF(k=60)
                raw_scores.setdefault(row['id'],{})['vector_score'] = row['score']


        if text_query:
            cleaned = _LUCENE_SPECIALS.sub('',text_query).strip()
            if cleaned:
                rows = await self._run(
                    "CALL db.index.fulltext.queryNodes('chunk_text_index', $q) "
                    "YIELD node, score "
                    f"WHERE node.user_id = $user_id AND {kind_filter} "
                    "RETURN node.id AS id, score LIMIT $k",
                    {"k":pool,"q":cleaned,"user_id":user_id,"kinds":kinds or []}
                )
                for rank, row in enumerate(rows, start=1):
                    rrf[row["id"]] = rrf.get(row["id"],0.0)+1.0/(60+rank) # RRF(k=60)
                    raw_scores.setdefault(row['id'],{})['fulltext_score'] = row['score']

        if not rrf:
            return []
        top_ids = [cid for cid,_ in sorted(rrf.items(),key=lambda kv:kv[1],reverse=True)[:limit]]
        #id 跨用户可以重复（文档md5相同），取节点必须叠加user_id锅炉防串用户
        node_rows = await self._run(
            "MATCH (c:Chunk) where c.id in $ids and c.user_id = $user_id return c",{"ids":top_ids,"user_id":user_id}
        )
        by_id = {node["c"]["id"]:node['c'] for node in node_rows}
        hits = []
        for cid in top_ids:
            node = by_id.get(cid,None)
            if not node:
                continue
            hits.append(ChunkHit(
                id=cid,kind=node.get("kind","doc"),source_id=node.get("source_id",""),
                source_name=node.get("source_name",""),chunk_index=node.get("chunk_index",0),
                text=node.get("text",""),score=rrf[cid],page=node.get("page"),
                image_paths=[
                    path for path in (node.get("image_paths") or []) if isinstance(path,str)
                ],
                metadata=raw_scores.get(cid,{}),
            ))
        return hits

    async def get_chunks_mentioning(self, user_id: str, entity_ids: list[str], limit: int) -> list[ChunkHit]:
        """提取指定实体的Chunk原文
        Chunk 按用户过滤：文档 md5 跨用户可重复，不同用户的同 id Chunk 是不同节点。
        """
        if not entity_ids:
            return []
        rows =await self._run(
            "MATCH (c:Chunk)-[:MENTIONS]->(e:Entity) "
            "where e.user_id = $user_id and e.id in $ids and c.user_id = $user_id return c limit $limit",
            {"user_id":user_id,"ids":entity_ids,"limit":limit}
        )
        return [
            ChunkHit(
                id=row["c"]["id"],kind=row["c"]["kind"] or "doc",source_id=row["c"]["source_id"] or "",
                source_name=row["c"]["source_name"] or "",chunk_index=row["c"]["chunk_index"] or 0,
                text=row['c'].get("text","") or "",score=None,page=row["c"].get("page"),
                image_paths=[
                    path for path in (row["c"].get("image_paths") or []) if isinstance(path,str)
                ],
                metadata={"via":"mentions"},
            ) for row in rows
        ]
    async def clear_source_data(self, user_id: str, source_type: str, source_id: str) -> list[str]:
        """删除源节点（连带来源级 MENTIONS 与 WIKI 边）、Chunk 及溯源关系；返回曾关联的实体 id。"""
        cand_rows = await self._run(
            "MATCH (src)-[:MENTIONS]->(e:Entity) "
            "WHERE src.id=$sid AND src.user_id=$uid AND (src:Note OR src:Doc) "
            "RETURN DISTINCT e.id AS eid",
            {"uid":user_id,"sid":source_id}
        )
        candidates = [row["eid"] for row in cand_rows]
        await self._tx(
            (
                "MATCH (src) WHERE (src:Note OR src:Doc) AND src.id=$sid AND src.user_id=$uid DETACH DELETE src",
                {"uid":user_id,"sid":source_id}
            ),
            (
                "MATCH (c:Chunk) WHERE c.user_id=$uid AND c.kind=$kind AND c.source_id=$sid DETACH DELETE c",
                {"uid":user_id,"kind":source_type,"sid":source_id}
            ),
            (
                "MATCH ()-[r:WIKI]->() "
                "WHERE r.user_id=$uid AND coalesce(r.source_note_id, r.source_id)=$sid "
                "DELETE r",
                {"uid":user_id,"sid":source_id}
            )
        )
        return candidates
    async def sweep_orphan_entities(self, user_id: str, candidate_entity_ids: list[str],
                                    removed_source_ids: list[str]) -> None:
        """孤儿清扫：摘除被删来源引用；无剩余引用无任何MENTIONS边的实体"""
        if not removed_source_ids or not candidate_entity_ids:
            return

        await self._run(
            "UNWIND $ids AS eid "
            "MATCH (e:Entity {user_id:$uid}) WHERE e.id = eid "
            "SET e.source_note_ids = [x IN coalesce(e.source_note_ids,[]) WHERE NOT x IN $removed] "
            "WITH e WHERE size(coalesce(e.source_note_ids,[])) = 0 "
            "AND NOT EXISTS { MATCH ()-[:MENTIONS]->(e) } "
            "DETACH DELETE e",
            {"ids":list(dict.fromkeys(candidate_entity_ids,None)), "uid":user_id,"removed":list(removed_source_ids)}
        )
    async def clear_all_docs(self, user_id: str) -> None:
        """清空该用户全部文档图谱：Doc 节点、doc Chunk,doc 溯源关系，最后孤儿清扫"""
        cand_rows = await self._run(
            "MATCH (d:Doc)-[:MENTIONS]->(e:Entity) where d.user_id = $user_id return DISTINCT e.id as eid",
            {"user_id":user_id}
        )
        doc_rows = await self._run(
            "MATCH (d:Doc) where d.user_id = $user_id return d.id as did",
            {"user_id":user_id}
        )
        candidates = [row['eid'] for row in cand_rows]
        removed_doc_ids = [row['did'] for row in doc_rows]
        await self._tx(
            ("MATCH (d:Doc) where d.user_id = $uid DETACH DELETE d",{"uid":user_id}),
            ("MATCH (c:Chunk) where c.user_id=$uid and c.kind='doc' DETACH DELETE c",{"uid":user_id}),
            ("MATCH ()-[r:RELATES_TO]->() WHERE r.user_id=$uid AND r.source_type='doc' DELETE r",{"uid":user_id})
        )
        return await self.sweep_orphan_entities(user_id,candidates,removed_doc_ids)
