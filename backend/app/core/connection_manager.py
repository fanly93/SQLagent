"""动态连接池管理器 — 按数据源 ID 管理独立的 SQLAlchemy AsyncEngine。

设计原则：
- 懒加载：首次查询某数据源时才创建连接池，之后从缓存获取
- 隔离：每个数据源拥有独立连接池，互不影响
- 清理：删除数据源时主动关闭并移除对应连接池
"""
import asyncio
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text

from app.core.encryption import decrypt_password

logger = logging.getLogger(__name__)

# 连接池参数
_POOL_CONFIG: dict[str, Any] = {
    "pool_size": 5,
    "max_overflow": 10,
    "pool_recycle": 3600,
    "pool_pre_ping": True,
    "echo": False,
}


class ConnectionPoolManager:
    """按数据源 ID 管理异步 MySQL 连接池的单例管理器。"""

    def __init__(self) -> None:
        self._engines: dict[str, AsyncEngine] = {}
        self._lock = asyncio.Lock()

    def _build_dsn(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        database_name: str,
    ) -> str:
        """构造 aiomysql 连接字符串（密码需为明文）。"""
        return (
            f"mysql+aiomysql://{username}:{password}"
            f"@{host}:{port}/{database_name}?charset=utf8mb4"
        )

    async def get_engine(
        self,
        datasource_id: str,
        host: str,
        port: int,
        username: str,
        encrypted_password: str,
        database_name: str,
    ) -> AsyncEngine:
        """获取指定数据源的异步引擎，不存在则创建并缓存。

        Args:
            datasource_id: 数据源 UUID
            encrypted_password: AES 加密后的密码（来自 sys_datasources）

        Returns:
            AsyncEngine 实例
        """
        if datasource_id in self._engines:
            return self._engines[datasource_id]

        async with self._lock:
            # 双重检查，防止并发创建
            if datasource_id in self._engines:
                return self._engines[datasource_id]

            plain_password = decrypt_password(encrypted_password)
            dsn = self._build_dsn(host, port, username, plain_password, database_name)
            engine = create_async_engine(dsn, **_POOL_CONFIG)
            self._engines[datasource_id] = engine
            logger.info("创建连接池: datasource_id=%s host=%s db=%s", datasource_id, host, database_name)
            return engine

    async def remove_engine(self, datasource_id: str) -> None:
        """关闭并移除指定数据源的连接池（删除数据源时调用）。"""
        async with self._lock:
            engine = self._engines.pop(datasource_id, None)
            if engine:
                await engine.dispose()
                logger.info("已销毁连接池: datasource_id=%s", datasource_id)

    async def test_connection(
        self,
        host: str,
        port: int,
        username: str,
        plain_password: str,
        database_name: str,
    ) -> tuple[bool, str]:
        """测试数据库连接（不使用连接池，建立临时连接后立即释放）。

        Returns:
            (success: bool, message: str)
        """
        dsn = self._build_dsn(host, port, username, plain_password, database_name)
        engine = create_async_engine(dsn, pool_pre_ping=True, echo=False)
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True, "连接成功"
        except Exception as e:
            logger.warning("连接测试失败: %s", e)
            return False, str(e)
        finally:
            await engine.dispose()

    def get_session_factory(self, datasource_id: str) -> sessionmaker | None:
        """获取指定数据源的异步 Session 工厂（引擎必须已创建）。"""
        engine = self._engines.get(datasource_id)
        if not engine:
            return None
        return sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def dispose_all(self) -> None:
        """关闭所有连接池（应用退出时调用）。"""
        async with self._lock:
            for ds_id, engine in list(self._engines.items()):
                await engine.dispose()
                logger.info("关闭连接池: datasource_id=%s", ds_id)
            self._engines.clear()


# 全局单例
pool_manager = ConnectionPoolManager()
