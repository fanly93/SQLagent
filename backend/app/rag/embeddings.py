"""Embedding 模型加载 — 统一通过 get_embeddings() 获取实例。

使用 DashScope text-embedding-v4（OpenAI 兼容接口），
tiktoken_enabled=False 是必须配置项（DashScope 接受原始字符串，不接受 token IDs）。
"""
from functools import lru_cache

from langchain_openai import OpenAIEmbeddings

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embeddings() -> OpenAIEmbeddings:
    """获取 Embedding 实例（单例，避免重复初始化）。"""
    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=settings.DASHSCOPE_API_KEY,
        base_url=settings.DASHSCOPE_BASE_URL,
        tiktoken_enabled=False,
        check_embedding_ctx_length=False,
    )
