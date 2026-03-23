"""会话管理 API 路由。

GET    /api/conversations              — 获取会话列表
POST   /api/conversations              — 创建新会话
PUT    /api/conversations/{id}         — 更新会话标题
DELETE /api/conversations/{id}         — 删除会话
GET    /api/conversations/{id}/messages — 获取历史消息
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import ConversationCreate, ConversationOut, ConversationUpdate, MessageOut
from app.core.database import get_session
from app.services import conversation_service as svc
from app.services.datasource_service import get_active_datasource

router = APIRouter(prefix="/api/conversations", tags=["会话管理"])


async def _get_or_404(conv_id: str, session: AsyncSession = Depends(get_session)):
    conv = await svc.get_conversation(session, conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail=f"会话不存在: {conv_id}")
    return conv


@router.get("", response_model=list[ConversationOut], summary="获取会话列表")
async def list_conversations(session: AsyncSession = Depends(get_session)):
    return await svc.list_conversations(session)


@router.post("", response_model=ConversationOut, status_code=201, summary="创建新会话")
async def create_conversation(
    body: ConversationCreate,
    session: AsyncSession = Depends(get_session),
):
    # 自动关联当前活跃数据源
    active_ds = await get_active_datasource(session)
    datasource_id = active_ds.id if active_ds else None
    return await svc.create_conversation(session, title=body.title, datasource_id=datasource_id)


@router.put("/{conv_id}", response_model=ConversationOut, summary="更新会话标题")
async def update_conversation(
    conv_id: str,
    body: ConversationUpdate,
    session: AsyncSession = Depends(get_session),
):
    conv = await _get_or_404(conv_id, session)
    return await svc.update_conversation_title(session, conv, body.title)


@router.delete("/{conv_id}", status_code=204, summary="删除会话")
async def delete_conversation(
    conv_id: str,
    session: AsyncSession = Depends(get_session),
):
    conv = await _get_or_404(conv_id, session)
    await svc.delete_conversation(session, conv)


@router.get("/{conv_id}/messages", response_model=list[MessageOut], summary="获取会话历史消息")
async def get_messages(conv_id: str, session: AsyncSession = Depends(get_session)):
    await _get_or_404(conv_id, session)
    return await svc.get_messages(session, conv_id)
