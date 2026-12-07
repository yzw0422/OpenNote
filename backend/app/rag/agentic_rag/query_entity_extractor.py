"""
从用户问句抽取实体候选词；优先LLM解析，失败回落规则分词
图谱实体匹配依赖【实体名】，而RAG传入的是整个问题，直接对整个问题进行search_entities
的模糊匹配几乎命中不了。先用LLM解析，再用规则分词。
"""

import json
import re
from typing import Any
from app.core.logger_handler import logger
from app.core.settings import settings
_JSON_ARRAY_RE = re.compile(r"\[.*]",flags=re.DOTALL)

# 问句常见噪声词：这些词不该被当作实体名，规则兜底时剔除
_NOISE = {
    "是什么", "有哪些", "相关", "关系", "什么", "怎么", "如何", "为什么", "区别",
    "关于", "请问", "介绍", "讲下", "介绍下", "介绍介绍", "介绍一下", "讲一下",
    "讲一讲", "说说", "说一下", "科普一下", "who", "what", "is", "are",
    "which", "的", "和", "与", "或", "呢", "吗", "啊",
}

def _extract_json_array(text: str) -> list[str]:
     stripped = text.strip()
     if stripped.startswith("```"):
         stripped = re.sub(r"^```[a-zA-Z]*\n", "", stripped)
         stripped = re.sub(r"^```$", "", stripped).strip()
     match = _JSON_ARRAY_RE.search(stripped)
     if not match:
         raise ValueError(f"无法从文本 {text} 中提取 JSON 数组")
     parsed = json.loads(match.group(0))
     if not isinstance(parsed, list):
         raise ValueError(f"提取到的 JSON 数组不是列表类型：{parsed}")
     return [x for x in parsed if isinstance(x, str) and x.strip()]
def _fallback_candidates(query:str)->list[str]:
    """无LLM时使用规则拆词，按常见分隔符拆分后，剔噪声、去重、截断。"""
    parts = re.split(r"[\s,，。！？!?、;；:：/（）()]+", query)
    candidates = []
    for part in parts:
        word = part.strip()
        if not word or word.lower() in _NOISE:
            continue
        if word.lower()==word and len(word)>=20:
            continue
        if word not in candidates:
            candidates.append(word)
    return candidates[:5]

class QueryEntityExtractor:
    def __init__(self,chat_model:Any|None=None,prompt_template:str|None=None):
        self.chat_model = chat_model
        self.prompt_template = prompt_template

    @staticmethod
    def _load_prompt()->str:
        try:
            from app.utils.prompt_loader import load_prompt
            return load_prompt("query_entity_extraction_prompt")
        except Exception as e:
            return "Return only a JSON array of entity names from the question. Question: {query}"
    @classmethod
    def _create_default_chat_model(cls):
        from app.utils.factory import create_chat_openai
        return create_chat_openai(
            model=settings.OPENAI_MODEL_NAME or "deepseek-v4-flash",
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_URL,
            streaming=False,
            top_p=0.7
        )
    async def extract(self,query:str)->list[str]:
        candidates:list[str]=[]
        model = self._resolve_chat_model()
        if model is None:
            candidates=_fallback_candidates(query)
            return candidates
        try:
            from langchain_core.messages import HumanMessage
            prompt = self.prompt_template.replace("{query}",query)
            response = await model.ainvoke(prompt)
            content = getattr(response,"content",response)
            if isinstance(content,str):
                candidates = _extract_json_array(content)
        except Exception as e:
            logger.warning(f"LLM 查询实体抽取失败，回落规则：{query}:{e}")
            candidates=[]
        if not candidates:
            candidates=_fallback_candidates(query)
        return candidates


    def _resolve_chat_model(self):
        """优先复用后台已预热的 chat_model,未就绪时回落自建兜底"""
        if self.chat_model:
            return self.chat_model
        try:
            from app.core.background_init import init_manager
            if init_manager.chat_model:
                return init_manager.chat_model
        except Exception as e:
            pass
        return self._create_default_chat_model()