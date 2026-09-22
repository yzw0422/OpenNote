import re
def extract_json(raw:str)->str:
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