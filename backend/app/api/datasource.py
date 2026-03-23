"""数据源管理 API 路由。

GET    /api/datasources            — 获取所有数据源列表
GET    /api/datasources/active     — 获取当前活跃数据源
POST   /api/datasources            — 添加新数据源
PUT    /api/datasources/{id}       — 更新数据源配置
DELETE /api/datasources/{id}       — 删除数据源（演示库不可删）
POST   /api/datasources/{id}/test  — 测试数据源连接
POST   /api/datasources/{id}/activate     — 切换活跃数据源
POST   /api/datasources/{id}/sync-schema  — 手动刷新 Schema + 重建 FAISS 索引
"""
import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import DatasourceCreate, DatasourceOut, DatasourceUpdate
from app.core.database import get_session
from app.services import datasource_service as svc

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/datasources", tags=["数据源管理"])


# ── 通用依赖：获取数据源或 404 ────────────────────────────────────────────────

async def _get_or_404(ds_id: str, session: AsyncSession = Depends(get_session)):
    ds = await svc.get_datasource(session, ds_id)
    if not ds:
        raise HTTPException(status_code=404, detail=f"数据源不存在: {ds_id}")
    return ds


# ── GET /api/datasources/active（需要在 /{id} 路由之前注册）─────────────────

@router.get("/active", response_model=DatasourceOut | None, summary="获取当前活跃数据源")
async def get_active(session: AsyncSession = Depends(get_session)):
    return await svc.get_active_datasource(session)


# ── GET /api/datasources ─────────────────────────────────────────────────────

@router.get("", response_model=list[DatasourceOut], summary="获取所有数据源列表")
async def list_datasources(session: AsyncSession = Depends(get_session)):
    return await svc.list_datasources(session)


# ── POST /api/datasources ────────────────────────────────────────────────────

@router.post("", response_model=DatasourceOut, status_code=201, summary="添加新数据源")
async def create_datasource(
    body: DatasourceCreate,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
):
    # 先测试连接
    ok, msg = await svc.test_datasource_connection(
        body.host, body.port, body.username, body.password, body.database_name
    )
    if not ok:
        raise HTTPException(status_code=400, detail=f"数据库连接失败: {msg}")

    ds = await svc.create_datasource(
        session,
        name=body.name,
        host=body.host,
        port=body.port,
        username=body.username,
        plain_password=body.password,
        database_name=body.database_name,
        description=body.description,
    )
    ds.status = "connected"
    await session.commit()
    await session.refresh(ds)

    # 后台异步构建 FAISS 索引
    background_tasks.add_task(_bg_sync_schema, ds.id)
    return ds


# ── PUT /api/datasources/{id} ────────────────────────────────────────────────

@router.put("/{ds_id}", response_model=DatasourceOut, summary="更新数据源配置")
async def update_datasource(
    ds_id: str,
    body: DatasourceUpdate,
    session: AsyncSession = Depends(get_session),
):
    ds = await _get_or_404(ds_id, session)
    update_fields = body.model_dump(exclude_none=True)
    return await svc.update_datasource(session, ds, **update_fields)


# ── DELETE /api/datasources/{id} ─────────────────────────────────────────────

@router.delete("/{ds_id}", status_code=204, summary="删除数据源")
async def delete_datasource(
    ds_id: str,
    session: AsyncSession = Depends(get_session),
):
    ds = await _get_or_404(ds_id, session)
    try:
        await svc.delete_datasource(session, ds)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── POST /api/datasources/{id}/test ──────────────────────────────────────────

@router.post("/{ds_id}/test", summary="测试数据源连接")
async def test_connection(ds_id: str, session: AsyncSession = Depends(get_session)):
    from app.core.encryption import decrypt_password

    ds = await _get_or_404(ds_id, session)
    plain_pw = decrypt_password(ds.password)
    ok, msg = await svc.test_datasource_connection(
        ds.host, ds.port, ds.username, plain_pw, ds.database_name
    )
    # 同步更新状态
    ds.status = "connected" if ok else "error"
    await session.commit()
    return {"success": ok, "message": msg}


# ── POST /api/datasources/{id}/activate ──────────────────────────────────────

@router.post("/{ds_id}/activate", response_model=DatasourceOut, summary="切换活跃数据源")
async def activate_datasource(ds_id: str, session: AsyncSession = Depends(get_session)):
    try:
        return await svc.activate_datasource(session, ds_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── POST /api/datasources/{id}/sync-schema ───────────────────────────────────

@router.post("/{ds_id}/sync-schema", summary="手动刷新 Schema + 重建 FAISS 索引")
async def sync_schema(
    ds_id: str,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
):
    await _get_or_404(ds_id, session)
    background_tasks.add_task(_bg_sync_schema, ds_id)
    return {"message": "Schema 同步已在后台启动", "datasource_id": ds_id}


# ── 后台任务 ──────────────────────────────────────────────────────────────────

async def _bg_sync_schema(ds_id: str) -> None:
    """后台异步触发 Schema 提取 + FAISS 索引构建。"""
    from app.core.database import AsyncSessionLocal
    from app.models.datasource import Datasource

    async with AsyncSessionLocal() as session:
        ds = await session.get(Datasource, ds_id)
        if ds:
            try:
                await svc.sync_schema(session, ds)
            except Exception as e:
                logger.error("后台 Schema 同步失败: datasource_id=%s err=%s", ds_id, e)
