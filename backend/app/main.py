import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import close_db, init_db
from app.core.connection_manager import pool_manager

# 确保 ORM 模型被导入，以便 create_all 能识别所有表
from app.models import datasource, conversation, message  # noqa: F401

# API 路由
from app.api import datasource as datasource_router
from app.api import conversation as conversation_router
from app.api import chat as chat_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await init_db()
        logger.info("系统数据库初始化完成")
    except Exception as e:
        logger.warning(f"系统数据库连接失败，部分功能不可用: {e}")
    yield
    try:
        await pool_manager.dispose_all()
    except Exception:
        pass
    try:
        await close_db()
    except Exception:
        pass


app = FastAPI(
    title="智能问数系统",
    description="基于大模型的 Text-to-SQL 智能数据分析系统",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(datasource_router.router)
app.include_router(conversation_router.router)
app.include_router(chat_router.router)


@app.get("/health", tags=["系统"])
async def health_check():
    return {"status": "ok", "service": "sql-agent", "version": "0.2.0"}
