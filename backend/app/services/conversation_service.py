"""会话管理业务逻辑 — 会话 CRUD + 消息存储 + 历史加载。"""
import logging
from datetime import datetime

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.message import Message

logger = logging.getLogger(__name__)


# ── 会话 CRUD ─────────────────────────────────────────────────────────────────

async def list_conversations(session: AsyncSession) -> list[Conversation]:
    result = await session.execute(
        select(Conversation).order_by(Conversation.updated_at.desc())
    )
    return list(result.scalars().all())


async def get_conversation(session: AsyncSession, conv_id: str) -> Conversation | None:
    return await session.get(Conversation, conv_id)


async def create_conversation(
    session: AsyncSession,
    title: str = "新对话",
    datasource_id: str | None = None,
) -> Conversation:
    conv = Conversation(title=title, datasource_id=datasource_id)
    session.add(conv)
    await session.commit()
    await session.refresh(conv)
    return conv


async def update_conversation_title(
    session: AsyncSession,
    conv: Conversation,
    title: str,
) -> Conversation:
    conv.title = title
    conv.updated_at = datetime.utcnow()
    await session.commit()
    await session.refresh(conv)
    return conv


async def delete_conversation(session: AsyncSession, conv: Conversation) -> None:
    await session.delete(conv)
    await session.commit()


# ── 消息管理 ──────────────────────────────────────────────────────────────────

async def get_messages(session: AsyncSession, conv_id: str) -> list[Message]:
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at.asc())
    )
    return list(result.scalars().all())


async def save_user_message(
    session: AsyncSession,
    conversation_id: str,
    content: str,
    datasource_id: str | None = None,
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        role="user",
        content=content,
        datasource_id=datasource_id,
    )
    session.add(msg)
    # 同步更新会话 updated_at
    conv = await session.get(Conversation, conversation_id)
    if conv:
        conv.updated_at = datetime.utcnow()
    await session.commit()
    await session.refresh(msg)
    return msg


async def save_assistant_message(
    session: AsyncSession,
    conversation_id: str,
    content: str,
    sql_query: str | None = None,
    query_result: dict | None = None,
    chart_config: dict | None = None,
    datasource_id: str | None = None,
    token_usage: int | None = None,
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=content,
        sql_query=sql_query,
        query_result=query_result,
        chart_config=chart_config,
        datasource_id=datasource_id,
        token_usage=token_usage,
    )
    session.add(msg)
    conv = await session.get(Conversation, conversation_id)
    if conv:
        conv.updated_at = datetime.utcnow()
    await session.commit()
    await session.refresh(msg)
    return msg


async def load_history_messages(
    session: AsyncSession,
    conversation_id: str,
    limit: int = 20,
) -> list[HumanMessage | AIMessage]:
    """加载最近 N 条消息，转换为 LangChain 消息格式。"""
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    messages = list(reversed(result.scalars().all()))

    lc_messages = []
    for msg in messages:
        if msg.role == "user":
            lc_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant" and msg.content:
            lc_messages.append(AIMessage(content=msg.content))
    return lc_messages


async def auto_title_conversation(
    session: AsyncSession,
    conv: Conversation,
    first_question: str,
) -> None:
    """根据首条消息自动生成会话标题（截取前 20 字）。"""
    if conv.title == "新对话":
        title = first_question[:20].strip()
        if len(first_question) > 20:
            title += "..."
        conv.title = title
        conv.updated_at = datetime.utcnow()
        await session.commit()
