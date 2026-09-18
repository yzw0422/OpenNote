import re

from app.rag.agentic_rag.schema import Evidence

# 检索的内容的来源
_SOURCE_LABELS ={
    "note":"笔记",
    "knowledge_base":"知识库",
    "graph":"知识图谱",
    "web":"外部搜索",
}

def _normalize_content(content: str) -> str:
    return re.sub(r"\s+"," ",content).strip().lower() # 移除多个空格并转换为小写

def merge_evidence(evidences:list[Evidence],limit:int=8)->list[Evidence]:
    merged:list[Evidence] = []
    seen_source_ids:set[tuple[str,str]]=set()
    seen_content:set[str]=set()

    for evidence in evidences:
        source_id = (evidence.source,evidence.id)
        if source_id in seen_source_ids:
            continue
        content_key = _normalize_content(evidence.content)
        if not content_key or (content_key and content_key in seen_content):
            continue
        seen_source_ids.add(source_id)
        seen_content.add(content_key)
        merged.append(evidence)
        if len(merged)>limit:
            break
    return merged

def format_evidence_context(evidences:list[Evidence],max_chars:int=6000)->str:
    parts:list[str]=[]
    used=0
    for index,evidence in enumerate(evidences,start=1):
        label = _SOURCE_LABELS[evidence.source]
        header = f"[[{index}] 来源:{label}《{evidence.title}》"
        lines = [header]
        if evidence.url:
            lines.append(f"URL: {evidence.url}")
        lines.append(evidence.content)
        block = "\n".join(lines)
        separator = "\n\n" if parts else ""
        if used +len(separator)+len(block)>max_chars:
            break
        parts.append(block)
        used+=len(block)+len(separator)
    return "\n\n".join(parts)
