"""LLM 实体/关系抽取：优先 JSON mode(response_format),失败回落提示词+正则兜底"""

import json
import re

from app.core.logger_handler import logger

from app.graph.schemas.graph import ExtractResult,ExtractedEntity,ExtractedRelation
from app.utils.prompt_loader import load_prompt


def _extract_json(raw:str)->str:
    """从LLM输出中提取JSON格式"""
    raw=raw.strip()
    if raw.startswith("```"):
        raw = re.sub("```[a-zA-Z]*\n", "", raw)
        raw = re.sub(r"\n```$", "", raw).strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or start > end:
        raise ValueError("JSON格式错误")
    return raw[start:end+1]

def _fallback_extract_json(text:str,raw:str)->ExtractResult:
    """正则兜底，极端情况下从原始文本提取 [[...]] 与重复名词，保证不空手而归"""
    entities = []
    for m in re.finditer(r"\[\[([^\[\]]+)\]\]", text or ""):
        name = m.group(1).strip()
        if name and all(e.name != name for e in entities):
            entities.append(ExtractedEntity(name=name))
    return ExtractResult(entities=entities,relations=[])


async def extract_entities(title:str,content:str,chat_model)->ExtractResult:
    """调用LLM抽取实体和关系，返回结构化ExtractResult"""
    prompt = load_prompt('entity_extraction_prompt').replace('{title}',title or '').replace('{content}',content or '')[:6000]
    result = None

    #路径一：优先JSON mode
    if hasattr(chat_model,'with_config') or True:
        try:
            from langchain_core.messages import HumanMessage
            bound = chat_model.bind(response_format={"type":"json_object"})
            resp = await bound.ainvoke([HumanMessage(content=prompt)])
            raw = resp.content.strip()
            parsed = json.loads(_extract_json(raw))
            result = ExtractResult(
                entities=[ExtractedEntity(**e) for e in parsed.get('entities',[])],
                relations=[ExtractedRelation(**r) for r in parsed.get('relations',[])]
            )
        except Exception as e:
            logger.error(f"【实体抽取】JSON mode 抽取失败: {e}")
            result = None
    #路径二：提示词+正则兜底
    if result is None:
        try:
            from langchain_core.messages import HumanMessage
            resp = await chat_model.ainvoke([HumanMessage(content=prompt)])
            parsed = json.loads(_extract_json(resp.content.strip()))
            result = ExtractResult(
                entities=[ExtractedEntity(**e) for e in parsed.get('entities',[])],
                relations=[ExtractedRelation(**r) for r in parsed.get('relations',[])]
            )
        except Exception as e:
            logger.info(f"【实体抽取】提示词+正则兜底 抽取失败: {e}")
            result = _fallback_extract_json(content or "","")

    return result

