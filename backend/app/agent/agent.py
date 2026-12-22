"""
POST /chat/agent/query/stream   ──→ 图跑到 interrupt → 发 interrupt 帧，pending=run-1，保留 thread
                                    前端弹审批框
POST /chat/agent/resume         ──→ 读 pending=run-1（服务端取，不信客户端）
                                    ①校验：pending 匹配 + 最新 checkpoint 仍有 __interrupt__
                                    ②重建图，Command(resume={"decisions":[...]})，thread_id 不变
                                    ③跑完 aget_state
                                        ├ 又有中断 → 再发 interrupt 帧，pending 仍是 run-1   ← 回到第②步
                                        └ 无中断   → 落镜像 + done 帧
"""
import asyncio
import inspect
import json
import re
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage, BaseMessage
from langchain_core.tools import BaseTool
from langgraph.types import Command

from app.core.settings import settings
from app.agent.agent_tools import (
    create_note_tool,
    get_note_by_id_tool,
    get_note_stats_tool,
    get_related_notes_tool,
    get_today_reviews_tool,
    get_user_info_tools,
    get_thinking_callback_from_context,
    mark_reviewed_tool,
    search_notes_tool,
    set_current_user_id,
    set_thinking_callback,
    update_note_tool,
    delete_note_tool,
    what_time_is_now,
)
from app.agent.agent_middleware import DEFAULT_APPROVAL_TOOLS, get_middleware
from app.agent.agent_rag_tool import init_rag_guard, search_rag, set_web_search_enabled
from app.services.chat_timeline import append_timeline_event
from app.agent.checkpoint.mysql_saver import MySQLCheckpointSaver
from app.core.logger_handler import logger
from app.services import session_manager as sm
from app.utils.prompt_loader import load_prompt
from app.services.session_lock import get_session_lock


class AgentFactory:
    """
    生产Agent 工厂类
    支持：
    - 每次调用全新的 create-agent 编译图实例
    - 动态注入工具、提示词、模型配置、中间件
    - 支持异步流式调用（astream_event v2）
    """
    def __init__(
            self,
            model:str="deepseek-v4-flash",
            api_key:str|None=None,
            default_tools:list[BaseTool]|None=None,
            default_middleware:list|None=None,
            default_system_prompt:str|None=None,
            approval_tools:dict|None=None,
    ):
        """
        初始化工厂配置（仅配置，不创建实例）
        :param model: 模型名称
        :param api_key: API 密钥
        :param default_tools: 默认工具
        :param default_middleware: 默认中间件
        :param default_system_prompt: 默认系统提示
        :param approval_tools: HITL审批工具
        """
        self.model = model
        self.api_key = api_key or settings.OPENAI_API_KEY or None
        # 中间件构建依赖审批工具配置，必须先完成赋值再初始化中间件。
        self.approval_tools = approval_tools or DEFAULT_APPROVAL_TOOLS
        self.default_tools = default_tools or self._get_default_tools()
        self.default_middleware = default_middleware or self._get_default_middleware()
        self.default_system_prompt = default_system_prompt or self._get_default_system_prompt()

    @staticmethod
    def _get_default_tools()->list[BaseTool]:
            """获取默认工具列表"""
            return [
                what_time_is_now,
                get_user_info_tools,
                search_rag,
                get_related_notes_tool,
                create_note_tool,
                mark_reviewed_tool,
                get_today_reviews_tool,
                get_note_stats_tool,
                get_note_by_id_tool,
                search_notes_tool,
                update_note_tool,
                delete_note_tool,
            ]
    def _get_default_middleware(self)->list:
        """获取默认中间件列表"""
        from app.agent.agent_middleware import get_middleware
        middleware = get_middleware(self.approval_tools)
        if not middleware:
            raise RuntimeError("Agent 默认中间件为空，拒绝以降级模式启动")
        return middleware

    @staticmethod
    def _get_default_system_prompt()->str:
        """获取默认系统提示"""
        return load_prompt("main_prompt")

    def _create_chat_model(self,custom_model:str|None=None):
        """内部方法：创建聊天模型实例（统一OpenAI 兼容协议）"""
        from app.utils.factory import create_chat_openai
        model = custom_model or settings.OPENAI_MODEL_NAME or "deepseek-v4-flash"
        logger.info(f"创建模型实例，模型名称: {model}")
        return create_chat_openai(
            model=model,
            api_key=self.api_key or None,
            base_url=settings.OPENAI_BASE_URL or None,
            streaming=True,
            top_p=0.7
        )
    def create_agent(
            self,
            custom_tools:list[BaseTool]|None=None,
            custom_model:str|None=None,
            custom_system_prompt:str|None=None,
            **kwargs
    ):
        """核心工厂方法：创建create_agent 实例,每次调用都会生成新的实例"""
        chat_model = self._create_chat_model(custom_model)
        tools = custom_tools or self.default_tools
        system_prompt = custom_system_prompt or self.default_system_prompt

        return create_agent(
            model=chat_model,
            tools=tools,
            system_prompt=system_prompt,
            middleware=self.default_middleware,
            checkpointer=get_checkpoint(),
            **kwargs
        )
# 全局共享的 checkpointer:懒加载，测试可 monkeypatch get_checkpointer
_checkpointer = None
_checkpointer_factory = None

def get_checkpoint():
    """返回全局MySQL CheckpointSaver 实例"""
    global _checkpointer
    if _checkpointer is None:
        from app.db.db_config import AsyncSessionLocal
        _checkpointer = MySQLCheckpointSaver(session_factory=AsyncSessionLocal)
    return _checkpointer
agent_factory = AgentFactory()
def reset_checkpoint():
    """测试用，重置全局 CheckpointSaver 实例为 None"""
    global _checkpointer
    _checkpointer = None

def get_agent():
    return agent_factory.create_agent()

_HISTORY_TOOL_MAX_TURNS = 6
_HISTORY_TOOL_MAX_CALLS = 8
_HISTORY_TOOL_ARGS_CHARS = 1200
_HISTORY_TOOL_OUTPUT_CHARS = 3000
_HISTORY_TOOL_OUTPUT_LIMITS = {
    # 默认笔记清单的目的就是让模型在后续轮次继续使用其中的 note_id。
    "get_note_stats_tool": 6500,
    # 笔记详情含正文，需要在后续轮次继续引用同一篇笔记时保留完整可用内容。
    "get_note_by_id_tool": 12500,
}
_SENSITIVE_KEY_MARKERS = (
    "token",
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
)
_JWT_PATTERN = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*$")


def _is_sensitive_key(key:Any)->bool:
    normalized = str(key).lower().replace("-","_")
    return any(marker in normalized for marker in _SENSITIVE_KEY_MARKERS)


def _redact_sensitive_tool_data(value:Any)->Any:
    """递归隐藏工具参数中的凭证，避免时间线与历史上下文保存原始密钥。"""
    if isinstance(value,dict):
        return {
            key: "[已脱敏]" if _is_sensitive_key(key) else _redact_sensitive_tool_data(item)
            for key,item in value.items()
        }
    if isinstance(value,(list,tuple)):
        return [_redact_sensitive_tool_data(item) for item in value]
    if isinstance(value,str) and _JWT_PATTERN.fullmatch(value):
        return "[已脱敏]"
    return value


def _clip_tool_text(value:Any,limit:int)->str:
    """把工具参数或结果转换为有界文本，保留头部供模型继续推理。"""
    if isinstance(value,BaseMessage):
        text = _content_to_text(value.content)
    elif isinstance(value,str):
        text = value
    elif value is None:
        text = ""
    else:
        try:
            text = json.dumps(value,ensure_ascii=False,default=str)
        except Exception:
            text = str(value)
    if len(text)<=limit:
        return text
    suffix = "\n…（内容过长，已截断）"
    return text[:max(0,limit-len(suffix))]+suffix


def _bounded_tool_args(value:Any)->dict[str,Any]:
    """工具调用参数必须是 dict；参数整体过长时包装为明确标注的截断文本。"""
    clean = _redact_sensitive_tool_data(value)
    if isinstance(clean,dict):
        args = clean
    elif clean in (None,""):
        args = {}
    else:
        args = {"value":clean}
    serialized = _clip_tool_text(args,_HISTORY_TOOL_ARGS_CHARS+1)
    if len(serialized)<=_HISTORY_TOOL_ARGS_CHARS:
        return args
    return {"_truncated_arguments":_clip_tool_text(args,_HISTORY_TOOL_ARGS_CHARS)}


def _tool_records_from_timeline(timeline:list[dict]|None)->list[dict[str,Any]]:
    """从持久化时间线还原已完成的工具调用，忽略尚未返回的调用。"""
    pending_by_id:dict[str,list[dict[str,Any]]] = {}
    pending_by_name:dict[str,list[dict[str,Any]]] = {}
    records:list[dict[str,Any]] = []

    for event in timeline or []:
        if not isinstance(event,dict) or event.get("type")!="thinking":
            continue
        stage = event.get("stage")
        details = event.get("details")
        if stage not in {"tool_start","tool_end","tool_error"}:
            continue
        if not isinstance(details,dict):
            continue
        tool = details.get("tool")
        if not isinstance(tool,str) or not tool:
            continue
        call_id = details.get("tool_call_id")
        call_id = str(call_id) if call_id not in (None,"") else None

        if stage=="tool_start":
            pending = {
                "tool":tool,
                "args":details.get("tool_input"),
                "call_id":call_id,
            }
            if call_id:
                pending_by_id.setdefault(call_id,[]).append(pending)
            pending_by_name.setdefault(tool,[]).append(pending)
            continue

        started = None
        if call_id and pending_by_id.get(call_id):
            started = pending_by_id[call_id].pop(0)
        if started is None and pending_by_name.get(tool):
            started = pending_by_name[tool].pop(0)
        if started is not None:
            # 两个索引指向同一对象，完成时同步移除，避免无 ID 的后续事件误配。
            if started.get("call_id") and pending_by_id.get(started["call_id"]):
                pending_by_id[started["call_id"]].remove(started)
            if pending_by_name.get(tool) and started in pending_by_name[tool]:
                pending_by_name[tool].remove(started)

        is_error = stage=="tool_error"
        output = details.get("error") if is_error else details.get("tool_output")
        records.append({
            "tool":tool,
            "args":started.get("args") if started else {},
            "output":output,
            "error":is_error,
        })
    return records


def _historical_tool_messages(
        timeline:list[dict]|None,
        turn_index:int,
        limit:int,
)->list[BaseMessage]:
    """把一轮历史工具轨迹还原为合法的 AIMessage(tool_calls)+ToolMessage 序列。"""
    records = _tool_records_from_timeline(timeline)[-limit:] if limit>0 else []
    if not records:
        return []

    tool_calls = []
    tool_messages:list[BaseMessage] = []
    for record_index,record in enumerate(records,start=1):
        call_id = f"call_history_{turn_index}_{record_index}"
        output_limit = _HISTORY_TOOL_OUTPUT_LIMITS.get(
            record["tool"],
            _HISTORY_TOOL_OUTPUT_CHARS,
        )
        tool_calls.append({
            "name":record["tool"],
            "args":_bounded_tool_args(record["args"]),
            "id":call_id,
            "type":"tool_call",
        })
        if record["error"]:
            output = f"工具执行失败：{_clip_tool_text(record['output'],output_limit)}"
        else:
            output = _clip_tool_text(record["output"],output_limit)
            if not output:
                output = "工具已执行，但没有返回可展示的结果。"
        tool_messages.append(ToolMessage(
            content=output,
            tool_call_id=call_id,
            name=record["tool"],
            status="error" if record["error"] else "success",
        ))
    return [AIMessage(content="",tool_calls=tool_calls),*tool_messages]


def _build_chat_history(
        history:list[tuple]|None,
        timelines:list[list[dict]]|None=None,
)->list[BaseMessage]:
    """将旧轮次还原为 Human/工具调用/工具结果/AI 消息，供下一轮模型使用。"""
    turns = list(history or [])
    timeline_rows = list(timelines or [])
    tool_budget = _HISTORY_TOOL_MAX_CALLS
    messages_by_turn:dict[int,list[BaseMessage]] = {}

    # 只回填最近若干轮中的最近工具调用，优先保留最新的执行事实。
    for turn_index in range(len(turns)-1,max(-1,len(turns)-_HISTORY_TOOL_MAX_TURNS-1),-1):
        if tool_budget<=0:
            break
        timeline = timeline_rows[turn_index] if turn_index<len(timeline_rows) else []
        count = min(tool_budget,len(_tool_records_from_timeline(timeline)))
        selected = _historical_tool_messages(timeline,turn_index,count)
        if selected:
            messages_by_turn[turn_index] = selected
            tool_budget -= count

    chat_history:list[BaseMessage] = []
    for turn_index,(user_msg,assistant_msg) in enumerate(turns):
        chat_history.append(HumanMessage(content=user_msg))
        chat_history.extend(messages_by_turn.get(turn_index,[]))
        chat_history.append(AIMessage(content=assistant_msg))
    return chat_history

def _content_to_text(content)->str:
    """把消息内容归一化为纯文本，兼容字符串、内容块和空值。"""
    if isinstance(content,str):
        return content
    if isinstance(content,list):
        parts = []
        for item in content:
            if isinstance(item,dict):
                parts.append(str(item.get("text","")))
            elif item is not None:
                parts.append(str(item))
        return "".join(parts)
    if content is None:
        return ""
    return str(content)

def _collect_steps(messages:list[BaseMessage])->list[dict]:
    """从消息状态中提取工具调用步骤（AIMessage.tool_calls <-> ToolMessage）"""
    steps = []
    for msg in messages:
        if not isinstance(msg, AIMessage):
            continue
        for tool_call in getattr(msg, "tool_calls", []) or []:
            tool_output = None
            for other in messages:
                if isinstance(other,ToolMessage) and other.tool_call_id==tool_call.get("id"):
                    tool_output = _content_to_text(other.content)
                    break
            steps.append({
                "thought":None,
                "tool":tool_call.get("name"),
                "tool_input":_redact_sensitive_tool_data(tool_call.get("args")),
                "tool_output":tool_output
            })
    return steps
async def get_agent_response(
        query:str,
        history:list[tuple]|None=None,
        user_id:str|None=None,
        custom_tools:list[BaseTool]|None=None,
        timelines:list[list[dict]]|None=None,
        **kwargs
):
    """获取Agent响应（使用工厂创建实例）"""
    if user_id:
        set_current_user_id(user_id)
    # 非流式路径使用一次性 thread：checkpointer 要求 configurable 含 thread_id，
    # run 结束后删除该 thread，保持“无状态一次性调用”语义（流式持久化是 Task 5 的事）
    thread_id = str(uuid.uuid4())
    saver = None
    saw_interrupt = False
    steps = []

    try:

        saver=get_checkpoint()
        #1.从工厂获取全新的Agent编译图实例。
        agent = agent_factory.create_agent(custom_tools=custom_tools,**kwargs)

        #2.构建历史消息
        chat_history = _build_chat_history(history,timelines)
        config = {"configurable":{"thread_id":thread_id}}
        state = await agent.ainvoke(
            input={"messages":[*chat_history,HumanMessage(content=query)]},
            config=config,
        )
        messages = state.get("messages",[])
        final = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
        response = (final.content or "") if final else None
        steps = _collect_steps(messages)
        # 4. HITL 中断检测：白名单工具请求会停在 __interrupt__，此时不得删除
        # thread（保持可恢复/可检查），返回结构化信号而非误导性文本答复。
        snapshot = await agent.aget_state(config)
        if _interrupt_payload(snapshot) is not None:
            saw_interrupt = True
            return {
                "response":"该操作需要人工审批（命中审批白名单工具），非流式调用无法完成审批；"
                            "已保留执行现场，请使用流式 resume 接口（get_agent_resume_stream_response）"
                            "携带 run_id 继续。",
                "steps":steps,
                "interrupted":True,
                "run_id":thread_id
            }
        return {
            "response":response if response else "抱歉，我无法理解你的问题。",
            "steps":steps,
        }
    except Exception as e:
        logger.error(f"Agent 执行错误：{str(e)}",exc_info=True)
        return {
            "response":f"抱歉，处理您的请求时出现了错误：{str(e)}",
            "steps":steps,
        }
    finally:
        # 仅无中断时清理一次性thread;中断时保留现场供 resume/检查。
        if saver is not None and not saw_interrupt:
            try:
                await saver.adelete_thread(thread_id)
            except Exception as e:
                logger.warning(f"删除 thread {thread_id} 失败：{str(e)}",exc_info=True)

def _thread_config(run_id:str)->dict:
    """返回线程配置字典"""
    return {"configurable":{"thread_id":run_id}}


def _system_prompt_for_run(rag_context:str,pre_retrieval_enabled:bool)->str:
    """按本轮检索模式渲染系统提示，避免关闭前置检索后遗留空的 {context}。"""
    if rag_context:
        context_text = rag_context
    elif pre_retrieval_enabled:
        context_text = (
            "本轮已执行前置检索，但没有找到可注入的资料。不要声称已经检索到资料；"
            "如需继续查找，可按需调用相关工具。"
        )
    else:
        context_text = (
            "本轮未启用前置检索。若回答需要用户的笔记、知识库或文档依据，"
            "请主动调用 search_rag 按需检索；无需本地资料时可直接回答。"
        )
    return load_prompt("main_prompt").replace("{context}",context_text)


async def _last_human_query(messages:list[BaseMessage])->str:
    """取state中最后一个HumanMessage作为原始query."""
    for msg in reversed(messages):
        if isinstance(msg,HumanMessage):
            return msg.content
    return ""

def _interrupt_payload(snapshot)->dict|None:
    """从aget_state 快照中提取HITL 中断负载."""
    for interrupt in getattr(snapshot,"interrupts",[]) or ():
        value = getattr(interrupt,"value",None)
        if isinstance(value,dict) and "action_requests" in value:
            return value
    return None

def _extract_interrupted_payload(value)->dict|None:
    """从pending_write 值中提取HITL 负载"""
    candidates = list(value) if isinstance(value,list) else [value]
    for candidate in candidates:
        if isinstance(candidate,tuple) and len(candidate)==2:
            candidate=candidate[1]
        inner = getattr(candidate,"value",candidate)
        if isinstance(inner,dict) and "action_requests" in inner:
            return inner
    return None

async def read_pending_interrupt(run_id:str)->dict|None:
    """只读恢复：从checkpoint 读待审核中断负载与原始query
    返回 {'run_id','payload','query'}; 如果没有中断返回 None.
    """
    saver = get_checkpoint()
    try:
        tup = await saver.aget_tuple(_thread_config(run_id))
    except Exception as e:
        logger.error(f"读取 thread {run_id} 失败：{str(e)}",exc_info=True)
        return None
    if tup is None:
        return None
    payload = None
    for entry in (tup.pending_writes or []):
        # pending_writes 形态随版本而异：3 元组 (task_id, channel, value)
        # 或 4 元组 (task_id, channel, type, value)；value 取最后一项。
        if len(entry)<3:
            continue
        channel,value = entry[1],entry[-1]
        if channel!="__interrupt__":
            continue
        payload = _extract_interrupted_payload(value)
        if payload is not None:
            break
    if payload is None:
        return None
    messages =(tup.checkpoint.get("channel_values") or {}).get("messages",[])
    return {
        "run_id":run_id,
        "payload":payload,
        "query":await _last_human_query(messages)
    }
def _write_have_interrupt(pending_writes):
    """pending_writes 里是否有中断负载"""
    for entry in (pending_writes or []):
        if len(entry)<3:
            continue
        if entry[1]=="__interrupt__":
            return True
    return False

async def _pending_is_active(pending_run_id:str)->bool:
    """pending 指向的 run 是否仍在等审批。

        审批完成后 thread 会被保留（供查看审批前快照），此时最新 checkpoint
        已无中断。checkpoint 不存在或读取异常说明 pending 已失效；此时放行新问题，
        避免一条坏记录永久阻塞会话。
    """
    saver = get_checkpoint()
    if getattr(saver,"aget_tuple",None) is None:
        logger.warning(f"pending {pending_run_id} 无法校验：checkpointer 缺少 aget_tuple")
        return False
    try:
        tup = await saver.aget_tuple(_thread_config(pending_run_id))
    except Exception as e:
        logger.warning(f"pending {pending_run_id} 校验失败，按失效处理：{str(e)}")
        return False
    if tup is None:
        logger.warning(f"pending {pending_run_id} 对应的 checkpoint 不存在，按失效处理")
        return False
    try:
        return _write_have_interrupt(tup.pending_writes)
    except Exception as e:
        logger.warning(f"pending {pending_run_id} 的 checkpoint 数据异常，按失效处理：{str(e)}")
        return False

async def get_active_pending_run_id(session_id:str,user_id:str)->str|None:
    """返回仍然有效的 pending_run_id，并清理指向不存在/已结束 checkpoint 的旧记录。"""
    try:
        pending_run_id = await sm.session_manager.get_pending_run_id(session_id,user_id)
    except Exception as e:
        logger.warning(f"读取会话 {session_id} 的 pending 失败：{str(e)}")
        return None
    if not pending_run_id:
        return None
    if await _pending_is_active(pending_run_id):
        return pending_run_id

    # 清理前在会话锁内复查，避免与同进程内刚建立的 pending 发生竞争。
    async with get_session_lock(session_id):
        current = await sm.session_manager.get_pending_run_id(session_id,user_id)
        if not current:
            return None
        if await _pending_is_active(current):
            return current
        await sm.session_manager.set_pending_run_id(session_id,user_id,None)
        logger.warning(f"已清理会话 {session_id} 的失效 pending：{current}")
        return None

async def read_approval_snapshot(run_id:str)->dict|None:
    """读取该 run 的审批前快照（含已审批完成）：扫描 thread 历史找最新 __interrupt__。

    返回 {"run_id", "payload", "query", "checkpoint_id", "active"}；
    active=True 表示仍在等审批，False 表示已审批完成（thread 被保留）；
    该 run 从无审批返回 None。不编译图，saver 无历史方法时返回 None。
    """
    saver = get_checkpoint()
    if getattr(saver,"aget_tuple",None) is None or getattr(saver,"alist",None) is None:
        return None
    try:
        latest = await saver.aget_tuple(_thread_config(run_id))
    except Exception as e:
        logger.error(f"读取 thread {run_id} 失败：{str(e)}",exc_info=True)
        return None
    if latest is None:
        return None
    if _write_have_interrupt(latest.pending_writes):
        messages = (latest.checkpoint.get("channel_values") or {}).get("messages",[])
        for entry in latest.pending_writes:
            if len(entry)<3 or entry[1]!="__interrupt__":
                continue
            payload = _extract_interrupted_payload(entry[-1])
            if payload is not None:
                return {
                    "run_id":run_id,
                    "payload":payload,
                    "query":await _last_human_query(messages),
                    "checkpoint_id":latest.config['configurable'].get("checkpoint_id"),
                    "active":True,
                }
        return None
    try:
        async for hist in saver.alist(_thread_config(run_id)):
            cid = (hist.config.get("configurable") or {}).get("checkpoint_id")
            if not cid:
                continue
            tup = await saver.aget_tuple(
                {"configurable":{"thread_id":run_id,"checkpoint_id":cid}}
            )
            if tup is None or not _write_have_interrupt(tup.pending_writes):
                continue
            messages = (tup.checkpoint.get("channel_values") or {}).get("messages",[])
            for entry in tup.pending_writes:
                if len(entry)<3 or entry[1]!="__interrupt__":
                    continue
                payload = _extract_interrupted_payload(entry[-1])
                if payload is not None:
                    return {
                        "run_id":run_id,
                        "payload":payload,
                        "query":await _last_human_query(messages),
                        "checkpoint_id":cid,
                        "active":False,
                    }
    except Exception as e:
        logger.error(f"读取 thread {run_id} 历史失败：{str(e)}",exc_info=True)
        return None
    return None

def _message_text(output)->str:
    """从模型消息/终态输出提取文本"""
    return _content_to_text(getattr(output,"content",None))

async def _cancel_background_task(task:asyncio.Task)->None:
    """取消后台任务并等待其清理完成；可由 async generator 的 finally 安全调用。"""
    if not task.done():
        task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    except Exception as e:
        logger.warning(f"等待后台任务退出时出错：{str(e)}")

async def _client_disconnected(check:Callable[[],Awaitable[bool]]|None)->bool:
    """执行可选的客户端断开检查；检查失败不应中断正常生成。"""
    if check is None:
        return False
    try:
        return await check()
    except RuntimeError:
        return False

def _tool_call_id(event:dict,event_data:dict)->str|None:
    """统一工具事件 ID：优先模型 tool_call_id，其次 LangChain run_id。"""
    value = event_data.get("tool_call_id")
    tool_call = event_data.get("tool_call")
    if not value and isinstance(tool_call,dict):
        value = tool_call.get("id")
    if not value:
        value = event.get("run_id")
    return str(value) if value else None


def _is_internal_rag_model_event(event:dict)->bool:
    """工具内 Agentic RAG 的规划/评估模型事件不得进入主回答流。"""
    return (
        event.get("event") in {"on_chat_model_stream","on_chat_model_end"}
        and "internal_rag" in (event.get("tags") or [])
    )


async def _emit_agent_event(agent,inputs,config,thinking_queue,full_response,timeline):
    """执行 astream_event 并转发thinking/response 事件
    返回 （interrupted_payload_or_None,error_str_or_None）
    - 正常结束：检测 aget_state 的interrupts 负载，返回负载或者None
    - 异常结束：返回错误信息
    """
    async def emit_thinking(stage,content,details):
        event = {
            "type":"thinking",
            "stage":stage,
            "content":content,
            "details":details,
        }
        append_timeline_event(timeline,event)
        callback = get_thinking_callback_from_context()
        if callback is None:
            return
        result = callback(event)
        if inspect.isawaitable(result):
            await result
    async def emit_response(content:str):
        if not content:
            return
        full_response.append(content)
        append_timeline_event(timeline,{"type":"response","content":content})
        await thinking_queue.put({"type":"response","content":content})
    try:
        async for event in agent.astream_events(inputs,config=config,version="v2"):
            event_type = event.get("event")
            event_data = event.get("data") or {}
            if _is_internal_rag_model_event(event):
                continue
            if event_type=="on_chat_model_stream":
                chunk = event_data.get("chunk")
                if getattr(chunk,"tool_call_chunks",None):
                    continue # 跳过工具调用流式输出
                content = getattr(chunk,"content",None)
                if content is None and isinstance(chunk,dict):
                    content=chunk.get("content",None)
                if isinstance(content,str):
                    await emit_response(content)
                elif isinstance(content,list):
                    text = "".join(item.get("text","") for item in content if isinstance(item,dict))
                    await emit_response(text)
            elif event_type=="on_tool_start":
                tool=event.get("name","unknown_tool")
                tool_call_id=_tool_call_id(event,event_data)
                await emit_thinking("tool_start",f"正在调用 {tool}",
                                    {
                                        "tool":tool,
                                        "tool_call_id":tool_call_id,
                                        "tool_input":_redact_sensitive_tool_data(
                                            event_data.get("input")
                                        ),
                                    })
            elif event_type=="on_tool_end":
                tool=event.get("name","unknown_tool")
                tool_call_id=_tool_call_id(event,event_data)
                tool_output = event_data.get("output")
                if isinstance(tool_output,BaseMessage):
                    tool_output=_content_to_text(tool_output.content)
                await emit_thinking("tool_end",f"{tool} 已完成",{
                    "tool":tool,
                    "tool_call_id":tool_call_id,
                    "tool_output":tool_output,
                })
            elif event_type=="on_tool_error":
                tool=event.get("name","unknown_tool")
                tool_call_id=_tool_call_id(event,event_data)
                error=event_data.get("error",event_data.get("message","工具执行失败"))
                await emit_thinking("tool_error",f"{tool} 执行失败",{
                    "tool":tool,
                    "tool_call_id":tool_call_id,
                    "error":str(error),
                })
            elif event_type == "on_chat_model_end":
                # 非流式/假模型不产生 on_chat_model_stream，这里兜底收割最终文本；
                # 真实流式模型已逐块累积（full_response 非空）则跳过，避免重复。
                if not full_response:
                    await emit_response(_message_text(event_data.get("output")))
        # 结束后检查中断点：以 interrupts 负载判断是否中断
        snapshot = await agent.aget_state(config)
        return _interrupt_payload(snapshot),None
    except Exception as e:
        logger.error(f"执行 astream_events 失败：{str(e)}",exc_info=True)
        return None,str(e)
async def get_agent_stream_response(
        query:str,
        session_id:str,
        user_id:str,
        custom_tools:list[BaseTool]=None,
        rag_context:str="",
        rag_searched_queries:list[str]|None=None,
        pre_retrieval_enabled:bool=False,
        web_search_enabled:bool=False,
        initial_timeline:list[dict]|None=None,
        is_disconnected:Callable[[],Awaitable[bool]]|None=None,
        **kwargs
)->AsyncGenerator:
    """获取 Agent 流式响应（含 HITL 中断）。

    - 若会话存在 pending_run_id：发 PENDING_EXISTS error 帧结束。
    - 正常完成：写 ChatMessage 并删除 thread。
    - 遇 __interrupt__：写 pending_run_id，发 interrupt 帧结束（不落镜像）。
    - 同一会话的 run/resume 由会话锁串行化（app.services.session_lock，与
      DatabaseSessionManager 共用同一把锁）。锁由 run_agent 任务持有，覆盖
      「读 pending → 读历史 → 跑图 → 写 pending/落库」整个临界区，而不是 SSE
      生成器的存活期：客户端中途断开把生成器关掉，也不会提前放锁。
    """
    thinking_queue = asyncio.Queue()
    timeline = list(initial_timeline or [])
    agent_result_holder = {"interrupt":None,"error":None}
    agent_done = asyncio.Event()
    run_id = str(uuid.uuid4())

    async def thinking_callback(data:dict):
        logger.info(f"[思考过程]{data.get("stage","unknown_stage")}:{data.get("content","")}")
        await thinking_queue.put(data)

    async def run_agent():
        try:
            # 整次run持锁：同会话的run/resume/delete 串行化执行
            # 锁可重入，run 内部再调用 session_manager 的加锁方法不会自死锁
            async with get_session_lock(session_id):
                try:
                    set_current_user_id(user_id)
                    set_thinking_callback(thinking_callback)
                    init_rag_guard(rag_searched_queries)
                    set_web_search_enabled(web_search_enabled)

                    # 顶层守卫：仍在等审批时拒绝新问题；已审批完成的历史pending
                    # (thread被保留供查看)放行，其pending 会在下次中断时被覆盖。
                    pending = await get_active_pending_run_id(session_id,user_id)
                    if pending:
                        agent_result_holder['error'] = "PENDING_EXISTS"
                        return
                    session_data = await sm.session_manager.get_session(session_id,user_id)
                    history = session_data.get("history",[])
                    timelines = session_data.get("timelines",[])
                    chat_history = _build_chat_history(history,timelines)
                    system_prompt = _system_prompt_for_run(
                        rag_context,
                        pre_retrieval_enabled,
                    )
                    agent = agent_factory.create_agent(
                        custom_tools=custom_tools,
                        custom_system_prompt=system_prompt,
                        **kwargs
                    )
                    full_response=[]
                    inputs ={"messages":[*chat_history,HumanMessage(content=query)]}
                    config = _thread_config(run_id)
                    interrupted,error = await _emit_agent_event(
                        agent,inputs,config,thinking_queue,full_response,timeline
                    )
                    if error:
                        agent_result_holder['error']=error
                        return
                    if interrupted is not None:
                        # 等待用户审批：记录 run_id，不写镜像，保留 checkpoint。
                        # 先记 holder 再写 pending，保证 set_pending 失败时 finally
                        # 仍能看到中断而不误删已停靠的 thread。
                        agent_result_holder['interrupt']={"run_id":run_id,"payload":interrupted}
                        if pending and pending != run_id:
                            #覆盖上次已审批完成的历史thead,避免五索引孤儿越积越多
                            try:
                                await get_checkpoint().adelete_thread(pending)
                            except Exception as e:
                                logger.warning(f"删除历史 pending {pending} 失败：{str(e)}")
                        await sm.session_manager.set_pending_timeline(
                            session_id,user_id,run_id,timeline
                        )
                        await sm.session_manager.set_pending_run_id(session_id,user_id,run_id)
                        return
                    response = "".join(full_response) if full_response else "抱歉，我无法回答您的问题"
                    agent_result_holder['response']=response
                    #正常完成
                    await sm.session_manager.add_message(
                        session_id,user_id,query,response,timeline=timeline
                    )
                finally:
                    # 孤儿清理：仅无中断且非 PENDING_EXISTS 守卫时删除本 run 的 thread。
                    # 中断已记录 → 永不删除（pending 指向它）；守卫路径未产生 thread 内容 → 跳过。
                    if agent_result_holder.get('interrupt') is None and agent_result_holder.get('error') !="PENDING_EXISTS":
                        try:
                            await get_checkpoint().adelete_thread(run_id)
                        except Exception as e:
                            logger.warning(f"删除本 run {run_id} 失败：{str(e)}")
        except Exception as e:
            logger.error(f"运行代理时出错：{str(e)}")
            if agent_result_holder.get("interrupt") is None:
                agent_result_holder['error']=str(e)
        finally:
            agent_done.set()
    agent_task = asyncio.create_task(run_agent())
    try:
        yield f"data: {json.dumps({'type':'response','content':'','session_id':session_id},ensure_ascii=False)}\n\n"
        while not agent_done.is_set():
            if await _client_disconnected(is_disconnected):
                logger.info(f"客户端已断开，取消 Agent run {run_id}")
                return
            try:
                event = await asyncio.wait_for(thinking_queue.get(),timeout=0.1)
                yield f"data: {json.dumps(event,ensure_ascii=False)}\n\n"
                thinking_queue.task_done()
            except TimeoutError:
                continue
            while not thinking_queue.empty():
                try:
                    event = thinking_queue.get_nowait()
                    yield f"data: {json.dumps(event,ensure_ascii=False)}\n\n"
                    thinking_queue.task_done()
                except asyncio.QueueEmpty:
                    break
        await agent_task
        while not thinking_queue.empty():
            try:
                event = thinking_queue.get_nowait()
                yield f"data: {json.dumps(event,ensure_ascii=False)}\n\n"
                thinking_queue.task_done()
            except asyncio.QueueEmpty:
                break

        if agent_result_holder.get('interrupt'):
            payload = agent_result_holder['interrupt']
            yield f"data: {json.dumps({'type':'interrupt',**payload,'session_id':session_id},ensure_ascii=False)}\n\n"
            return
        if agent_result_holder.get('error'):
            content = agent_result_holder['error']
            yield f"data: {json.dumps({'type':'error','content':content,'session_id':session_id},ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type':'done'},ensure_ascii=False)}\n\n"
            return
        yield f"data: {json.dumps({'type':'done','session_id':session_id},ensure_ascii=False)}\n\n"
    except asyncio.CancelledError:
        logger.info(f"Agent 请求被取消，停止 run {run_id}")
        raise
    except Exception as e:
        logger.warning(f"处理代理响应时出错：{str(e)}")
        error_message = f"错误：{str(e)}"
        yield f"data: {json.dumps({'type':'error','content':error_message,'session_id':session_id},ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type':'done'},ensure_ascii=False)}\n\n"
    finally:
        # GeneratorExit、请求取消和任意提前 return 都会进入这里。
        await _cancel_background_task(agent_task)

async def get_agent_resume_stream_response(
        session_id:str,
        user_id:str,
        run_id:str,
        decisions:list,
        custom_tools:list[BaseTool]|None=None,
        is_disconnected:Callable[[],Awaitable[bool]]|None=None,
        **kwargs
)->AsyncGenerator[str,None]:
    """以相同 thread 恢复被中断的 run(Command(resume=...))
    - 校验该会话确有 pending_run_id == run_id,否则error
    - 完成：镜像落库、thread 保留供审计，并清除 pending
    - 再次 resume 同一完成run：ALREADY_COMPLETED error 帧(不重复执行)
    - 再次中断：更新payload 再发 interrupt 帧
    - 出错：不删thread、不清pending
    - 同一会话的 run/resume 由会话锁串行化
    """

    thinking_queue = asyncio.Queue()
    timeline: list[dict] = []
    agent_result_holder = {"interrupt":None,"error":None}
    agent_done = asyncio.Event()

    async def thinking_callback(data: dict):
        logger.info(f"【思考过程-恢复】{data.get('stage', 'unknown')}: {data.get('content', '')}")
        await thinking_queue.put(data)

    async def run_resume_agent():
        try:
            async with get_session_lock(session_id):
                set_current_user_id(user_id)
                set_thinking_callback(thinking_callback)
                pending = await get_active_pending_run_id(session_id,user_id)
                if pending!=run_id:
                    agent_result_holder['error'] = "RESUME_MISMATCH"
                    return
                timeline.extend(
                    await sm.session_manager.get_pending_timeline(
                        session_id,user_id,run_id
                    )
                )
                # 已完成重放保护：审批完成后 thread 被保留供查看，同一run再次
                # resume 不得重复执行工具/镜像落库。saver不可读时放行。
                saver = get_checkpoint()
                if getattr(saver,'aget_tuple',None):
                    try:
                        cur = await saver.aget_tuple(_thread_config(run_id))
                    except Exception as e:
                        logger.error(f"读取 run {run_id} 失败：{str(e)}")
                        agent_result_holder['error'] = "RESUME_CHECK_FAILED"
                        return
                    if cur is None:
                        agent_result_holder['error'] = "RESUME_MISMATCH"
                        return
                    if not _write_have_interrupt(cur.pending_writes):
                        agent_result_holder['error'] = "ALREADY_COMPLETED" # 已完成，不重复执行
                agent = agent_factory.create_agent(
                    custom_tools=custom_tools,**kwargs
                )
                config = _thread_config(run_id)
                decision_payloads = [
                    decision.model_dump(exclude_none=True)
                    if hasattr(decision,"model_dump")
                    else decision
                    for decision in decisions
                ]
                command = Command(resume={"decisions":decision_payloads})
                full_response = []
                interrupted,error = await _emit_agent_event(
                    agent,command,config,thinking_queue,full_response,timeline
                )
                if error:
                    agent_result_holder['error'] = error
                    return
                if interrupted:
                    agent_result_holder['interrupt'] = {"run_id":run_id,'payload':interrupted}
                    return

                # 完成：原始 query 从 checkpoint 读取（不依赖首跑请求参数）。
                # 审批 thread 保留供查看审批前快照，pending 保留到下次中断覆盖。
                snapshot = await agent.aget_state(config)
                messages = (snapshot.values or {}).get('messages',[]) or []
                query = await _last_human_query(messages)
                response = "".join(full_response) if full_response else "抱歉，我无法回答您的问题"
                await sm.session_manager.add_message(
                    session_id,user_id,query or "未知问题",response,timeline=timeline
                )
                agent_result_holder['response'] = response
                await sm.session_manager.set_pending_run_id(session_id,user_id,None)
                await sm.session_manager.clear_pending_timeline(session_id,user_id)
                # 删除checkpoint中的run
                await get_checkpoint().adelete_thread(run_id)

        except Exception as e:
            logger.error(f'恢复Agent运行时出错：{str(e)}')
            agent_result_holder['error'] = str(e)
        finally:
            agent_done.set()

    agent_task = asyncio.create_task(run_resume_agent())
    try:
        yield f"data: {json.dumps({'type': 'response', 'content': '', 'session_id': session_id}, ensure_ascii=False)}\n\n"
        while not agent_done.is_set():
            if await _client_disconnected(is_disconnected):
                logger.info(f"客户端已断开，取消 Agent resume run {run_id}")
                return
            try:
                event = await asyncio.wait_for(thinking_queue.get(), timeout=0.1)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                thinking_queue.task_done()
            except TimeoutError:
                continue
        while not thinking_queue.empty():
            try:
                event = thinking_queue.get_nowait()
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                thinking_queue.task_done()
            except asyncio.QueueEmpty:
                break
        await agent_task

        if agent_result_holder.get("interrupt"):
            payload = agent_result_holder["interrupt"]
            yield f"data: {json.dumps({'type': 'interrupt', **payload, 'session_id': session_id}, ensure_ascii=False)}\n\n"
            return
        if agent_result_holder.get("error"):
            yield f"data: {json.dumps({'type': 'error', 'content': agent_result_holder['error'], 'session_id': session_id}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
            return
        yield f"data: {json.dumps({'type': 'done', 'session_id': session_id}, ensure_ascii=False)}\n\n"
    except asyncio.CancelledError:
        logger.info(f"Agent resume 请求被取消，停止 run {run_id}")
        raise
    except Exception as e:
        logger.error(f"【Agent恢复响应】处理请求失败: {e}", exc_info=True)
        yield f"data: {json.dumps({'type': 'error', 'content': f'错误: {str(e)}', 'session_id': session_id}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
    finally:
        await _cancel_background_task(agent_task)
