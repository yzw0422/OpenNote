"""
Agent 中间件：观测增强+健壮性
自定义钩子（6 个）：
- before/after_agent、before/after_model：摘要日志（消息数/角色/字符数），不刷全量 messages；
- wrap_model_call（model_call_hook）：计时 + token 用量统计（usage_metadata）+ 慢调用告警
  + 经 thinking_callback contextvar 推送 model_metrics 思考事件；
- wrap_tool_call（tool_call_hook）：计时 + 参数截断日志。

追加官方中间件（3 个，防死循环与失败兜底，对齐旧 AgentExecutor 的 max_iterations）：
- ModelRetryMiddleware：模型调用失败退避重试；
- ToolRetryMiddleware：工具调用失败重试；
- ToolCallLimitMiddleware：单轮工具调用上限。
"""
import inspect
import time
from typing import Any

from langchain.agents import AgentState
from langchain.agents.middleware import (
  HumanInTheLoopMiddleware,
ModelRetryMiddleware,
ToolCallLimitMiddleware,
ToolRetryMiddleware,
after_agent,
after_model,
before_model,
before_agent,
wrap_model_call,
wrap_tool_call
)
from langgraph.runtime import Runtime

from app.agent.agent_tools import get_thinking_callback_from_context
from app.core.logger_handler import logger


def _describe_create_note(tool_call,state,runtime):
  """创建笔记审批摘要：只带标题、正文长度与开头预览，避免把全文塞进审批负载"""
  args = (tool_call.get("args")if isinstance(tool_call,dict) else {}) or {}
  title = args.get("title") or "(无标题)"
  content = args.get("content") or ""
  preview = content[:120]
  suffix = "..." if len(content) > 120 else ""
  return f"将创建笔记：{title}\n - 正文约有{len(content)}个字\n - 预览：{preview}{suffix}"
def _describe_delete_note(tool_call,state,runtime):
  """删除笔记审批摘要：只带笔记ID，避免把全文塞进审批负载"""
  args = (tool_call.get("args")if isinstance(tool_call,dict) else {}) or {}
  note_id = args.get("note_id") or "(无笔记ID)"
  return f"将删除笔记：{note_id}"

DEFAULT_APPROVAL_TOOLS:dict={
  "create_note_tool":{
    "allowed_decisions":["approve","reject"],
    "description":_describe_create_note,
  },
  "delete_note_tool":{
    "allowed_decisions":["approve","reject"],
    "description":"删除笔记",
  },

}
SLOW_MODEL_CALL_MS = 5000
TOOL_ARGS_LOG_LIMIT = 200

def _messages_summary(messages)->str:
  """把消息列表压缩为摘要：数量+角色序列+总字符数。"""
  roles =[type(m).__name__ for m in messages]
  chars = sum(len(str(getattr(m,"content",""))) for m in messages)
  return f"{len(messages)}条 {', '.join(roles)}，{chars}个字符"

@before_agent
def log_before_agent(state: AgentState,runtime: Runtime):
  """agent 运行前执行此函数"""
  logger.info(f"[before_agent] agent启动，输入：{_messages_summary(state.get('messages',[]))}")

@after_agent
def log_after_agent(state: AgentState,runtime: Runtime):
  """agent 运行后执行此函数"""
  logger.info(f"[after_agent] agent运行结束，输出：{_messages_summary(state.get('messages',[]))}")

@before_model
def log_before_model(state: AgentState,runtime: Runtime):
  """模型调用前执行此函数"""
  logger.info(f"[before_model] 模型调用前，输入：{_messages_summary(state.get('messages',[]))}")

@after_model
def log_after_model(state: AgentState,runtime: Runtime):
  """模型调用后执行此函数"""
  logger.info(f"[after_model] 模型调用后，输出：{_messages_summary(state.get('messages',[]))}")

def _extract_usage(response)->dict|None:
  """从模型调用响应中提取 token 用量统计"""
  messages = response.get("result") if isinstance(response,dict) else getattr(response,"content",None)
  if not messages:
    return None
  first = messages[0] if isinstance(messages,list) and messages else messages
  usage = getattr(first,"usage_metadata",None)
  if not usage:
    return None
  return {
    "input_token":usage.get("input_tokens"),
    "output_token":usage.get("output_tokens"),
    "total_token":usage.get("total_tokens"),
  }
async def _push_thinking(stage:str,content:str,details:dict):
  """经过 contextvar 回调推送thinking事件"""
  callback= get_thinking_callback_from_context()
  if callback is None:
    return
  result = callback({
    "type":"thinking",
    "stage":stage,
    "content":content,
    "details":details,
  })
  if inspect.iscoroutine(result):
    await result

@wrap_model_call
async def model_call_hook(request,handler):
  """model 调用包装：计时+token用量统计+慢调用告警+推送model_metrics思考事件"""
  start_time = time.perf_counter()
  response = await handler(request)
  duration_ms = (time.perf_counter() - start_time) * 1000
  model = getattr(response,"model",None)
  model_name = getattr(model,"model_name",None) or (type(model).__name__ if model  else None)
  usage = _extract_usage(response)
  usage_str = (f"in {usage['input_token']} out {usage['output_token']} total {usage['total_token']}") if usage else "无"
  logger.info(f"[model_call_hook] 模型调用，模型：{model_name}，耗时：{duration_ms:.2f}ms，token用量：{usage_str}")
  if duration_ms>SLOW_MODEL_CALL_MS:
    logger.warning(f"模型调用过慢：{model_name}，耗时：{duration_ms:.2f}ms")
  if usage is not None:
    await _push_thinking("model_metrics","模型调用完成",{
      "model":model_name,"duration_ms":duration_ms,**usage
    })
  return response

@wrap_tool_call
async def tool_call_hook(request,handler):
  """tool 调用包装：计时+参数截断日（thinking 事件由agent.py 的on_tool_start/end 负责）"""
  tool_call = getattr(request,"tool_call",None)
  name = tool_call.get("name") or "unknown_tool"
  args=str(tool_call.get("args")) or ""
  if len(args) > TOOL_ARGS_LOG_LIMIT:
    args = args[:TOOL_ARGS_LOG_LIMIT]+"..."
  start_time = time.perf_counter()
  response = await handler(request)
  duration_ms = (time.perf_counter() - start_time) * 1000
  logger.info(f"[tool_call_hook] 工具调用，工具：{name}，耗时：{duration_ms:.2f}ms，参数：{args}")
  return response

def get_middleware(approval_tools:dict|None=None):
  """返回本模块的所有中间件（自定义钩子+官方中间件+HITL 审批中间件）"""
  middleware = [
    log_before_agent,
    log_after_agent,
    log_before_model,
    log_after_model,
    tool_call_hook,
    model_call_hook
  ]
  if ModelRetryMiddleware is not None:
    middleware+=[
      ModelRetryMiddleware(max_retries=2),
      ToolRetryMiddleware(max_retries=2),
      ToolCallLimitMiddleware(run_limit=5)
    ]
  if HumanInTheLoopMiddleware is not None:
    middleware.append(HumanInTheLoopMiddleware(
      interrupt_on=approval_tools or DEFAULT_APPROVAL_TOOLS,
      description_prefix="工具执行需要你的确定",
    ))
  else:
    logger.warning("HumanInTheLoopMiddleware 不可用，审批中间件已禁用（降级模式）。")
  return middleware