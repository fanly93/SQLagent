"""LLM Factory — 统一封装 DeepSeek / Qwen / OpenAI，通过 provider 切换。

三家模型均使用 ChatOpenAI（均兼容 OpenAI 接口），仅通过 api_key + base_url 区分厂商。
Embedding 使用 OpenAIEmbeddings + DashScope 兼容接口（tiktoken_enabled=False）。
"""
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.core.config import settings


def get_llm(
    provider: str | None = None,
    temperature: float = 0,
    max_tokens: int = 2048,
    streaming: bool = False,
) -> ChatOpenAI:
    """返回统一的 ChatOpenAI 实例，通过 provider 区分厂商配置。

    Args:
        provider: "deepseek" | "qwen" | "openai"；None 时读 DEFAULT_LLM_PROVIDER
        temperature: 生成温度（0 = 确定性输出，适合 SQL 生成）
        max_tokens: 最大输出 token 数
        streaming: 是否开启流式模式

    Returns:
        ChatOpenAI 实例（三家厂商统一类型）
    """
    p = provider or settings.DEFAULT_LLM_PROVIDER

    if p == "deepseek":
        return ChatOpenAI(
            model=settings.DEEPSEEK_MODEL,
            api_key=settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=streaming,
        )

    if p == "qwen":
        return ChatOpenAI(
            model=settings.QWEN_MODEL,
            api_key=settings.DASHSCOPE_API_KEY,
            base_url=settings.DASHSCOPE_BASE_URL,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=streaming,
            # qwen3 系列默认开启思考模式，关闭以节省 token 并简化解析
            extra_body={"enable_thinking": False},
        )

    if p == "openai":
        return ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=streaming,
        )

    raise ValueError(
        f"未知的 LLM provider: {p!r}，支持 'deepseek' / 'qwen' / 'openai'"
    )


def get_embeddings() -> OpenAIEmbeddings:
    """返回 DashScope text-embedding-v4 的 OpenAIEmbeddings 实例。

    关键配置：
    - tiktoken_enabled=False：DashScope 接受原始字符串，传 token IDs 报 400
    - check_embedding_ctx_length=False：避免 tiktoken 长度检查报错
    """
    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=settings.DASHSCOPE_API_KEY,
        base_url=settings.DASHSCOPE_BASE_URL,
        tiktoken_enabled=False,
        check_embedding_ctx_length=False,
    )
