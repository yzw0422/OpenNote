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


def _parse_result(raw: str) -> ExtractResult:
    """把模型输出解析为强类型抽取结果。"""
    parsed = json.loads(_extract_json(raw))
    return ExtractResult(
        entities=[ExtractedEntity(**entity) for entity in parsed.get("entities", [])],
        relations=[ExtractedRelation(**relation) for relation in parsed.get("relations", [])],
    )


async def _invoke_json_mode(chat_model, prompt: str) -> ExtractResult:
    """使用 JSON mode 调用模型，确保单次请求结果可被安全解析。"""
    from langchain_core.messages import HumanMessage

    bound = chat_model.bind(response_format={"type": "json_object"})
    response = await bound.ainvoke([HumanMessage(content=prompt)])
    return _parse_result(response.content.strip())


async def extract_entities(title:str,content:str,chat_model)->ExtractResult:
    """调用LLM抽取实体和关系，返回结构化ExtractResult"""
    prompt = (
        load_prompt("entity_extraction_prompt")
        .replace("{title}", title or "")
        .replace("{content}", content or "")[:6000]
    )
    result: ExtractResult | None = None

    # 路径一：标准提示词 + JSON mode
    try:
        result = await _invoke_json_mode(chat_model, prompt)
    except Exception as e:
        logger.error(f"【实体抽取】JSON mode 抽取失败: {e}")

    # 路径二：有正文却返回空实体时，使用文档/表格专用提示词重试一次。
    if (result is None or not result.entities) and (content or "").strip():
        retry_prompt = (
            load_prompt("entity_extraction_retry_prompt")
            .replace("{title}", title or "")
            .replace("{content}", content or "")[:6000]
        )
        try:
            retry_result = await _invoke_json_mode(chat_model, retry_prompt)
            if retry_result.entities:
                return retry_result
            logger.warning("【实体抽取】文档/表格重试后仍返回空实体")
        except Exception as e:
            logger.warning(f"【实体抽取】文档/表格重试失败: {e}")

    if result is not None:
        return result

    # 路径三：异常情况下的保守正则兜底
    fallback = _fallback_extract_json(content or "", "")
    if fallback.entities:
        return fallback

    logger.error("【实体抽取】所有抽取路径均未得到实体")
    return ExtractResult(entities=[], relations=[])

