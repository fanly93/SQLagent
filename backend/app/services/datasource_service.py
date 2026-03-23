"""数据源管理业务逻辑 — CRUD / 测试连接 / 切换活跃源 / Schema 同步。"""
import logging
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.connection_manager import pool_manager
from app.core.encryption import decrypt_password, encrypt_password
from app.models.datasource import Datasource

logger = logging.getLogger(__name__)


async def list_datasources(session: AsyncSession) -> list[Datasource]:
    result = await session.execute(
        select(Datasource).order_by(Datasource.created_at.asc())
    )
    return list(result.scalars().all())


async def get_datasource(session: AsyncSession, ds_id: str) -> Datasource | None:
    return await session.get(Datasource, ds_id)


async def get_active_datasource(session: AsyncSession) -> Datasource | None:
    result = await session.execute(
        select(Datasource).where(Datasource.is_active == True)  # noqa: E712
    )
    return result.scalar_one_or_none()


async def create_datasource(
    session: AsyncSession,
    name: str,
    host: str,
    port: int,
    username: str,
    plain_password: str,
    database_name: str,
    description: str | None = None,
    is_demo: bool = False,
) -> Datasource:
    ds = Datasource(
        name=name,
        host=host,
        port=port,
        username=username,
        password=encrypt_password(plain_password),
        database_name=database_name,
        description=description,
        is_demo=is_demo,
        status="disconnected",
    )
    session.add(ds)
    await session.commit()
    await session.refresh(ds)
    return ds


async def update_datasource(
    session: AsyncSession,
    ds: Datasource,
    **fields,
) -> Datasource:
    """更新数据源字段，明文密码自动加密。"""
    for key, value in fields.items():
        if value is None:
            continue
        if key == "password":
            value = encrypt_password(value)
        setattr(ds, key, value)
    ds.updated_at = datetime.utcnow()
    await session.commit()
    await session.refresh(ds)
    # 配置变更后销毁旧连接池，下次查询时重新创建
    await pool_manager.remove_engine(ds.id)
    return ds


async def delete_datasource(session: AsyncSession, ds: Datasource) -> None:
    """删除数据源（演示库不可删除）。销毁连接池，删除 FAISS 索引。"""
    if ds.is_demo:
        raise ValueError("内置演示数据源不允许删除")
    await pool_manager.remove_engine(ds.id)
    _remove_faiss_index(ds.id)
    await session.delete(ds)
    await session.commit()


async def test_datasource_connection(
    host: str,
    port: int,
    username: str,
    plain_password: str,
    database_name: str,
) -> tuple[bool, str]:
    """测试数据库连接，返回 (success, message)。"""
    return await pool_manager.test_connection(
        host, port, username, plain_password, database_name
    )


async def activate_datasource(session: AsyncSession, ds_id: str) -> Datasource:
    """全局切换活跃数据源（仅一个为 is_active=True）。"""
    # 取消所有已有活跃
    await session.execute(
        update(Datasource).values(is_active=False)
    )
    # 设置新活跃
    await session.execute(
        update(Datasource).where(Datasource.id == ds_id).values(is_active=True)
    )
    await session.commit()
    ds = await session.get(Datasource, ds_id)
    if not ds:
        raise ValueError(f"数据源不存在: {ds_id}")
    return ds


async def sync_schema(session: AsyncSession, ds: Datasource) -> None:
    """触发 Schema 提取 + FAISS 索引重建（异步后台任务）。"""
    from app.rag.schema_loader import extract_schema_texts
    from app.rag.faiss_store import build_faiss_index

    plain_pw = decrypt_password(ds.password)
    schema_texts = await extract_schema_texts(
        host=ds.host,
        port=ds.port,
        username=ds.username,
        plain_password=plain_pw,
        database_name=ds.database_name,
    )
    await build_faiss_index(datasource_id=ds.id, schema_texts=schema_texts)

    ds.schema_synced_at = datetime.utcnow()
    ds.status = "connected"
    await session.commit()
    logger.info("Schema 同步完成: datasource_id=%s", ds.id)


def _remove_faiss_index(datasource_id: str) -> None:
    """删除 FAISS 索引目录。"""
    import shutil
    from pathlib import Path
    from app.core.config import settings

    index_dir = Path(settings.FAISS_INDEX_DIR) / datasource_id
    if index_dir.exists():
        shutil.rmtree(index_dir)
        logger.info("已删除 FAISS 索引: %s", index_dir)
