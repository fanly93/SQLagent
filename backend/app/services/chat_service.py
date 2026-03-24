"""查询编排服务 — 获取活跃数据源 → 调用 Agent → SSE 事件流收集。"""
import json
import logging
from typing import AsyncGenerator, Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.conversation_service import (
    load_history_messages,
    save_user_message,
    save_assistant_message,
    auto_title_conversation,
    get_conversation,
)
from app.services.datasource_service import get_active_datasource
from app.agents.graph import run_agent

logger = logging.getLogger(__name__)


async def handle_chat_query(
    session: AsyncSession,
    conversation_id: str,
    question: str,
    llm_provider: str | None = None,
) -> AsyncGenerator[str, None]:
    """处理聊天查询，返回 SSE 格式的字符串流。

    SSE 格式：
        event: {type}\n
        data: {json_data}\n\n

    Yields:
        SSE 格式字符串
    """
    # 1. 获取活跃数据源
    active_ds = await get_active_datasource(session)
    if not active_ds:
        yield _sse_str("error", {"message": "未配置活跃数据源，请先在左侧选择数据源", "code": "NO_ACTIVE_DATASOURCE"})
        yield _sse_str("done", {})
        return

    # 2. 获取/验证会话
    conv = await get_conversation(session, conversation_id)
    if not conv:
        yield _sse_str("error", {"message": f"会话不存在: {conversation_id}", "code": "CONV_NOT_FOUND"})
        yield _sse_str("done", {})
        return

    # 3. 保存用户消息
    await save_user_message(
        session,
        conversation_id=conversation_id,
        content=question,
        datasource_id=active_ds.id,
    )

    # 4. 自动设置会话标题（首条消息）
    await auto_title_conversation(session, conv, question)

    # 5. 加载历史消息
    history_messages = await load_history_messages(session, conversation_id, limit=20)

    # 6. 运行 Agent，收集事件
    collected_text = []
    final_sql = None
    final_result_data = None
    final_chart_config = None
    total_tokens = 0

    try:
        async for event in run_agent(
            question=question,
            datasource_id=active_ds.id,
            conversation_id=conversation_id,
            history_messages=history_messages,
            llm_provider=llm_provider,
        ):
            event_type = event.get("type", "")
            event_data = event.get("data", {})

            # 收集关键信息用于持久化
            if event_type == "text":
                collected_text.append(event_data.get("content", ""))
            elif event_type == "sql":
                final_sql = event_data.get("sql")
            elif event_type == "data":
                final_result_data = {
                    "columns": event_data.get("columns", []),
                    "rows": event_data.get("rows", []),
                }
            elif event_type == "chart":
                final_chart_config = event_data
            elif event_type == "done":
                total_tokens = event_data.get("total_tokens", 0)

            yield _sse_str(event_type, event_data)

    except Exception as e:
        logger.error("Agent 运行异常: conv_id=%s err=%s", conversation_id, e, exc_info=True)
        yield _sse_str("error", {"message": f"查询处理异常: {e}", "code": "AGENT_ERROR"})
        yield _sse_str("done", {})

    # 7. 保存助手消息到数据库
    assistant_content = "".join(collected_text) or (
        f"已执行查询：{final_sql}" if final_sql else "查询完成"
    )
    try:
        await save_assistant_message(
            session,
            conversation_id=conversation_id,
            content=assistant_content,
            sql_query=final_sql,
            query_result=final_result_data,
            chart_config=final_chart_config,
            datasource_id=active_ds.id,
            token_usage=total_tokens,
        )
    except Exception as e:
        logger.error("保存助手消息失败: %s", e)


def _sse_str(event_type: str, data: dict) -> str:
    """构造 SSE 格式字符串。"""
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
