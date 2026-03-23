import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import close_db, init_db

# 确保 ORM 模型被导入，以便 create_all 能识别所有表
from app.models import datasource, conversation, message  # noqa: F401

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
        await close_db()
    except Exception:
        pass


app = FastAPI(
    title="智能问数系统",
    description="基于大模型的 Text-to-SQL 智能数据分析系统",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["系统"])
async def health_check():
    return {"status": "ok", "service": "sql-agent"}
