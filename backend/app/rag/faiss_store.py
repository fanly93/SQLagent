"""FAISS 索引管理 — 按数据源隔离构建/检索/持久化。

索引目录结构：
    data/faiss/{datasource_id}/
        index.faiss     — FAISS 向量索引
        index.pkl       — LangChain 元数据
"""
import asyncio
import logging
from pathlib import Path

from langchain_community.vectorstores import FAISS

from app.core.config import settings
from app.rag.embeddings import get_embeddings

logger = logging.getLogger(__name__)


def _index_dir(datasource_id: str) -> Path:
    return Path(settings.FAISS_INDEX_DIR) / datasource_id


def _sync_build(datasource_id: str, schema_items: list[dict]) -> None:
    """同步构建并持久化 FAISS 索引。"""
    texts = [item["text"] for item in schema_items]
    metadatas = [item["metadata"] for item in schema_items]

    embeddings = get_embeddings()
    vectorstore = FAISS.from_texts(texts, embeddings, metadatas=metadatas)

    save_path = _index_dir(datasource_id)
    save_path.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(save_path))
    logger.info(
        "FAISS 索引构建完成: datasource_id=%s 文档数=%d 路径=%s",
        datasource_id, len(texts), save_path,
    )


async def build_faiss_index(
    datasource_id: str,
    schema_texts: list[dict],
) -> None:
    """异步构建 FAISS 索引（在线程池中运行同步构建）。"""
    await asyncio.to_thread(_sync_build, datasource_id, schema_texts)


def _sync_search(datasource_id: str, query: str, k: int) -> list[dict]:
    """同步相似度检索，返回 Top-K 相关 Schema 文本。"""
    index_dir = _index_dir(datasource_id)
    if not (index_dir / "index.faiss").exists():
        logger.warning("FAISS 索引不存在: %s", index_dir)
        return []

    embeddings = get_embeddings()
    vectorstore = FAISS.load_local(
        str(index_dir),
        embeddings,
        allow_dangerous_deserialization=True,
    )
    docs = vectorstore.similarity_search(query, k=k)
    return [
        {"text": doc.page_content, "metadata": doc.metadata}
        for doc in docs
    ]


async def search_schema(
    datasource_id: str,
    query: str,
    k: int = 5,
) -> list[dict]:
    """异步检索最相关的 Schema 片段，返回 Top-K 结果。

    Returns:
        list of {"text": str, "metadata": dict}
    """
    return await asyncio.to_thread(_sync_search, datasource_id, query, k)


def index_exists(datasource_id: str) -> bool:
    """检查 FAISS 索引是否已存在。"""
    return (_index_dir(datasource_id) / "index.faiss").exists()
