"""查询 SSE 流式接口。

POST /api/chat  — 自然语言查询，SSE 推送 thinking/sql/data/chart/text/error/done 事件
"""
import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import ChatRequest
from app.core.database import get_session
from app.services.chat_service import handle_chat_query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["查询"])


@router.post("/chat", summary="自然语言查询（SSE 流式响应）")
async def chat(
    body: ChatRequest,
    session: AsyncSession = Depends(get_session),
):
    """接收自然语言问题，通过 LangGraph Agent 生成 SQL 并执行，以 SSE 流式推送处理过程和结果。

    SSE 事件类型：
    - `thinking`：Agent 思考步骤提示
    - `sql`：生成的 SQL 语句
    - `data`：查询结果数据（columns + rows）
    - `chart`：ECharts 图表配置
    - `text`：文字解读内容
    - `error`：错误信息
    - `done`：流式结束（含 total_tokens）
    """
    return StreamingResponse(
        handle_chat_query(
            session=session,
            conversation_id=body.conversation_id,
            question=body.question,
            llm_provider=body.llm_provider,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
