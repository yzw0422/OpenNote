"""
定义agent的工具函数，包括获取用户的信息工具，获取当前时间的工具，搜索笔记的工具，获取用户的笔记的统计信息的工具
获取今日回顾列表的工具，标记回顾完成工具，创建笔记标记，关联笔记推荐工具
"""
import datetime
from collections.abc import Callable
from contextvars import ContextVar
from langchain_core.tools import tool
from app.core.background_init import init_manager
from app.core.logger_handler import logger
from app.db.db_config import AsyncSessionLocal
from app.utils.auth_utils import decode_django_jwt
from app.services.review_service import review_service
current_user_id_var : ContextVar[str]=ContextVar("current_user_id",default="")
thinking_callback_var: ContextVar[Callable|None]=ContextVar("thinking_callback",default=None)

def set_current_user_id(user_id: str):
    current_user_id_var.set(user_id)

def get_current_user_id_from_context()->str:
    return current_user_id_var.get()
def set_thinking_callback(callback):
    thinking_callback_var.set(callback)
def get_thinking_callback_from_context():
    return thinking_callback_var.get()

@tool(description="当前用户明确问自己的ID和用户名时，从JWT中获取当前用户的ID和用户名，参数维完整的JWT token字符串")
async def get_user_info_tools(token:str)->str:
    """获取用户信息工具"""
    payload = await decode_django_jwt(token)
    if payload:
        user_id = payload.get("user_id","未知")
        # 兼容两种claim 命名：本应用 generate_token 签发的是username
        # 部分外部/旧 token使用user_name
        user_name = payload.get("user_name") or payload.get("username") or "未知"
        return f"用户信息：\n- 用户ID:{user_id}\n- 用户名:{user_name}"
    else:
        return "无法解析JWT token,无法获取用户的信息"

@tool(description="语义搜索用户的笔记，根据关键词返回最相关的笔记列表。参数query为搜索关键词,top_k为返回的笔记数量，默认5条")
async def search_notes_tool(query:str,top_k:int=5)->str:
    """搜索笔记工具"""
    user_id = get_current_user_id_from_context()
    if not user_id:
        return "当前上下文没有用户ID,无法搜索笔记"
    async with AsyncSessionLocal() as db:
        try:
            results = await init_manager.note_service.search_notes(db,query_id=user_id,query=query,top_k=top_k)
            if not results:
                return f"未找到与关键词{query}相关的笔记"
            lines = [f"找到{len(results)}条与关键词{query}相关的笔记"]
            for i,note in enumerate(results,start=1):
                lines.append(f"{i}. **{note.title}**")
                if note.category:
                    lines.append(f"- 分类：{note.category}")
                if note.tags:
                    lines.append(f"- 标签：{', '.join(note.tags)}")
                lines.append(f"  内容预览：{note.content[:200]}...\n")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"搜索笔记时出错：{str(e)}")
            return f"搜索笔记时出错：{str(e)}"

@tool(description="获取当前时间，参数为空")
async  def what_time_is_now()->str:
    """获取当前时间工具"""
    return f"当前时间是：{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
@tool(description="获取用户的笔记统计信息，包括笔记总数、各分类（工作/学习/生活/项目）的笔记数量")
async def get_note_stats_tool()->str:
    """笔记统计助手"""
    user_id = get_current_user_id_from_context()
    if not user_id:
        return "错误：无法确认用户身份"
    async with AsyncSessionLocal() as db:
        try:
            stats = await init_manager.note_service.get_category_stats(db,user_id)
            lines = ["📊 笔记统计\n"]
            lines.append(f"笔记总数：{stats['total']}")
            lines.append("各分类:")
            for cat in stats['categories']:
              emoji = {'work': '💼', 'study': '📖', 'life': '🏠', 'project': '🚀'}.get(cat['category'], '📄')
              lines.append(f"  {emoji} {cat['category']}：{cat['count']}篇")
            if stats['uncategorized'] > 0:
                lines.append(f" 📄 未分类：{stats['uncategorized']}篇")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"获取笔记统计时出错：{str(e)}")
            return f"获取笔记统计时出错：{str(e)}"

@tool(description="获取今日待回顾的笔记列表。返回每篇笔记的标题、内容预览和回顾次数，帮助用户进行间隔重新复习。")
async def get_today_reviews_tool()->str:
    """获取今日回顾列表工具"""
    user_id = get_current_user_id_from_context()
    if not user_id:
        return "错误：无法确认用户的身份"
    async with AsyncSessionLocal() as db:
        try:
            reviews = await review_service.get_today_review(db,user_id)
            if not reviews:
                return "今日没有待回顾的笔记，继续保持！"
            lines =[f"📅 今日待回顾笔记（共 {len(reviews)} 篇）\n"]
            for i,rv in enumerate(reviews,start=1):
                lines.append(f"{i}.**{rv['title']}**\n")
                lines.append(f"   回顾次数：第{rv['review_count']+1}次\n")
                lines.append(f"   内容预览：{rv['content'][:200]}...\n")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"获取今日回顾列表时出错：{str(e)}")
            return f"获取今日回顾列表时出错：{str(e)}"
@tool(description="标记一篇笔记已回顾。参数note_id 为笔记Id.调用成功后笔记的下次回顾时间会自动按艾宾浩斯遗忘曲线延后")
async def mark_reviewed_tool(note_id:str)->str:
    """标记回顾完成工具"""
    user_id = get_current_user_id_from_context()
    if not user_id:
        return "错误：无法确认用户的身份"
    async with AsyncSessionLocal() as db:
        try:
            result = await review_service.mark_reviewed(db,note_id,user_id)
            if result['success']:
              return f"✅ 已标记回顾完成！第 {result['review_count']} 次回顾，下次回顾间隔 {result['interval_days']} 天。"
            else:
                return f"❌ 标记回顾失败：{result['message']}"
        except Exception as e:
            logger.error(f"标记回顾完成时出错：{str(e)}")
            return f"❌ 标记回顾完成时出错：{str(e)}"
@tool(description=(
    "创建一篇新笔记。参数title为笔记标题，content为笔记内容。"
    "(支持Markdown 格式，可选，不传则只创建标题)"
    "创建后会自动生成向量索引和智能标签。"
))
async def create_note_tool(title:str,content:str="")->str:
    """创建笔记工具"""
    user_id = get_current_user_id_from_context()
    if not user_id:
        return "错误：无法确认用户的身份"
    from app.schema.models import NoteCreate
    async with AsyncSessionLocal() as db:
        try:
            payload = NoteCreate(title=title,content=content)
            result = await init_manager.note_service.create_note(db,user_id,payload)
            return f"✅ 已创建笔记：{title}\n - ID :{result.id}\n- 标签和分类正在后台自动生成..."
        except Exception as e:
            logger.error(f"创建笔记时出错：{str(e)}")
            return f"❌ 创建笔记时出错：{str(e)}"
@tool(description="获取某篇笔记的关联推荐，包括语义相似度和知识库文档。参数note_id 为笔记ID,top_k 为返回推荐数量，默认5条")
async def get_related_notes_tool(note_id:str,top_k:int=5)->str:
    """获取关联推荐工具"""
    user_id = get_current_user_id_from_context()
    if not user_id:
        return "错误：无法确认用户的身份"
    async with AsyncSessionLocal() as db:
        try:
            related = await init_manager.note_service.get_related_notes(db,note_id,top_k)
            if not related:
                return "未找到关联推荐笔记或者知识库文档"
            lines = [f"🔗 关联推荐（共 {len(related)} 项）\n"]
            for i, item in enumerate(related, 1):
                source_label = "📝 笔记" if item['source'] == 'note' else "📚 知识库"
                lines.append(f"{i}. {source_label} — {item['title']}")
                lines.append(f"   相似度: {item['similarity']}")
                lines.append(f"   预览: {item['content_preview'][:100]}...\n")
            return "\n".join(lines)
        except Exception as e:
            logger.error(f"获取关联推荐失败: {e}")
            return f"获取关联推荐时出错: {str(e)}"