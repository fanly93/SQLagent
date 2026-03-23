"""
LLM Provider 接入测试脚本
=========================
三家模型厂商在 LangChain / LangGraph 框架下的完整接入验证，记录：
  - 基础调用（invoke）返回字段
  - 流式输出（stream / astream）字段
  - 函数调用（tool calling / bind_tools）字段
  - DashScope text-embedding-v4 嵌入测试

接入方式说明
-----------
Provider    | LangChain 类    | 说明
DeepSeek    | ChatDeepSeek    | langchain-deepseek 专属包，支持 reasoning_content
OpenAI      | ChatOpenAI      | langchain-openai，配置代理 base_url
Qwen (百炼) | ChatOpenAI      | 阿里云百炼兼容 OpenAI 接口，换 api_key + base_url 即可

运行：
    cd f:/projects/sql_agent
    backend/.venv/Scripts/python backend/tests/test_llm_providers.py
"""

import json
import math
import os
import sys
from pathlib import Path

# ── Windows 控制台 UTF-8 输出 ─────────────────────────────────────────────────
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# ── 加载 backend/.env ─────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, SystemMessage
from langchain_core.tools import tool


# ── 工具函数：格式化打印 ──────────────────────────────────────────────────────

SEP  = "-" * 68
SEP2 = "=" * 68


def section(title: str) -> None:
    print(f"\n{SEP2}\n  {title}\n{SEP2}")


def subsection(title: str) -> None:
    print(f"\n{SEP}\n  {title}\n{SEP}")


def dump_ai_message(msg: AIMessage, label: str = "AIMessage") -> None:
    """打印 AIMessage 的关键字段（供 Phase-2 编码参考）"""
    print(f"\n[{label}]")
    print(f"  Python type     : {type(msg).__name__}")
    print(f"  .id             : {msg.id}")
    print(f"  .content        : {msg.content!r:.120}")

    if msg.tool_calls:
        print(f"  .tool_calls     :")
        for tc in msg.tool_calls:
            print(f"    - name  : {tc['name']}")
            print(f"      args  : {tc['args']}")
            print(f"      id    : {tc['id']}")
            print(f"      type  : {tc.get('type', 'tool_call')}")
    else:
        print(f"  .tool_calls     : []")

    if msg.additional_kwargs:
        ak_str = json.dumps(msg.additional_kwargs, ensure_ascii=False)
        print(f"  .additional_kwargs: {ak_str[:200]}")

    if msg.response_metadata:
        print(f"  .response_metadata:")
        for k, v in msg.response_metadata.items():
            print(f"      {k}: {v}")

    if msg.usage_metadata:
        print(f"  .usage_metadata : {msg.usage_metadata}")


def dump_chunk_summary(full: AIMessageChunk | None, label: str = "AIMessageChunk") -> None:
    """打印流式输出累积后的 AIMessageChunk 字段"""
    if not full:
        return
    print(f"\n[{label} - 累积聚合结果]")
    print(f"  Python type       : {type(full).__name__}")
    print(f"  .content          : {full.content!r:.120}")
    print(f"  .tool_call_chunks : {full.tool_call_chunks}")
    print(f"  .tool_calls       : {full.tool_calls}")
    print(f"  .response_metadata: {full.response_metadata}")
    print(f"  .usage_metadata   : {full.usage_metadata}")


# ── 共用测试工具（模拟 SQL Agent 的 tool calling 场景）────────────────────────

@tool
def query_sales(year: int, month: int) -> str:
    """查询指定年月的销售额数据。

    Args:
        year:  年份，例如 2024
        month: 月份，1-12
    """
    return f"{year}年{month}月销售额为 ¥1,234,567"


@tool
def get_top_products(limit: int = 5) -> str:
    """获取销量最高的商品列表。

    Args:
        limit: 返回条数，默认 5
    """
    return f"Top-{limit} 商品：" + ", ".join(f"商品{i}" for i in range(1, limit + 1))


TOOLS = [query_sales, get_top_products]


# =============================================================================
# 1. DeepSeek  —  langchain-deepseek / ChatDeepSeek
# =============================================================================

def test_deepseek() -> None:
    section("1. DeepSeek  (langchain-deepseek / ChatDeepSeek)")

    try:
        from langchain_deepseek import ChatDeepSeek
    except ImportError:
        print("[SKIP] langchain-deepseek 未安装：pip install langchain-deepseek")
        return

    api_key  = os.environ.get("DEEPSEEK_API_KEY", "")
    model    = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
    if not api_key:
        print("[SKIP] 未配置 DEEPSEEK_API_KEY")
        return

    llm = ChatDeepSeek(
        model=model,
        api_key=api_key,
        temperature=0,
        max_tokens=512,
    )

    # 1-A 基础调用
    subsection("1-A  基础调用 invoke()")
    resp = llm.invoke([
        SystemMessage("你是一个数据分析助手，回答简洁。"),
        HumanMessage("2024年电商行业增速大概是多少？"),
    ])
    dump_ai_message(resp, "DeepSeek invoke()")

    # 1-B 流式输出
    subsection("1-B  流式输出 stream()")
    print("  [token stream]")
    full: AIMessageChunk | None = None
    for chunk in llm.stream("用一句话介绍 LangGraph"):
        print(chunk.content, end="", flush=True)
        full = chunk if full is None else full + chunk
    print()
    dump_chunk_summary(full, "DeepSeek stream()")

    # 1-C 函数调用
    subsection("1-C  函数调用 bind_tools() invoke()")
    llm_tools = llm.bind_tools(TOOLS)
    resp_tc = llm_tools.invoke("查询 2024年3月 销售额，并获取最畅销的 3 个商品")
    dump_ai_message(resp_tc, "DeepSeek bind_tools() invoke()")

    # 1-D 流式函数调用
    subsection("1-D  流式函数调用 bind_tools() stream()")
    print("  [tool_call_chunk stream]")
    gathered: AIMessageChunk | None = None
    for chunk in llm_tools.stream("查询 2024年6月 销售额"):
        gathered = chunk if gathered is None else gathered + chunk
        if chunk.tool_call_chunks:
            print(f"  chunk.tool_call_chunks = {chunk.tool_call_chunks}")
    dump_chunk_summary(gathered, "DeepSeek bind_tools() stream()")


# =============================================================================
# 2. OpenAI（代理 base_url）—  langchain-openai / ChatOpenAI
# =============================================================================

def test_openai() -> None:
    section("2. OpenAI  (langchain-openai / ChatOpenAI + 代理 base_url)")

    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        print("[SKIP] langchain-openai 未安装")
        return

    api_key  = os.environ.get("OPENAI_API_KEY", "")
    base_url = os.environ.get("OPENAI_BASE_URL", "") or None
    model    = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    if not api_key:
        print("[SKIP] 未配置 OPENAI_API_KEY")
        return

    llm = ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=base_url,
        temperature=0,
        max_tokens=512,
    )

    # 2-A 基础调用
    subsection("2-A  基础调用 invoke()")
    resp = llm.invoke([HumanMessage("2024年AI大模型发展趋势，用两句话概括")])
    dump_ai_message(resp, "OpenAI invoke()")

    # 2-B 流式输出
    subsection("2-B  流式输出 stream()")
    print("  [token stream]")
    full: AIMessageChunk | None = None
    for chunk in llm.stream("什么是 RAG？用两句话回答"):
        print(chunk.content, end="", flush=True)
        full = chunk if full is None else full + chunk
    print()
    dump_chunk_summary(full, "OpenAI stream()")

    # 2-C 函数调用
    subsection("2-C  函数调用 bind_tools() invoke()")
    llm_tools = llm.bind_tools(TOOLS)
    resp_tc = llm_tools.invoke("查询 2023年12月 的销售额")
    dump_ai_message(resp_tc, "OpenAI bind_tools() invoke()")

    # 2-D 流式函数调用
    subsection("2-D  流式函数调用 bind_tools() stream()")
    print("  [tool_call_chunk stream]")
    gathered: AIMessageChunk | None = None
    for chunk in llm_tools.stream("最畅销的 2 个商品是什么？"):
        gathered = chunk if gathered is None else gathered + chunk
        if chunk.tool_call_chunks:
            print(f"  chunk.tool_call_chunks = {chunk.tool_call_chunks}")
    dump_chunk_summary(gathered, "OpenAI bind_tools() stream()")


# =============================================================================
# 3. 阿里云百炼 Qwen  —  两种 LangChain 接入方式
#
#   方式 A（推荐）: ChatTongyi  langchain-community 原生 DashScope 集成
#      文档: https://docs.langchain.com/oss/python/integrations/chat/tongyi
#      特点: 原生支持 DashScope streaming/tool calling，result_format 等特性
#
#   方式 B: ChatOpenAI + DashScope OpenAI 兼容接口
#      base_url = https://dashscope.aliyuncs.com/compatible-mode/v1
#      特点: 无缝迁移 OpenAI 代码，同一套接口管理三家模型
# =============================================================================

def test_qwen_tongyi() -> None:
    """方式 A — ChatTongyi（langchain-community 原生 DashScope 集成）
    结论: qwen3.5-plus 仅在 OpenAI 兼容接口可用，原生 API 返回 url error
    实际项目推荐方式 B（ChatOpenAI + compat endpoint）
    """
    section("3-A. 阿里云百炼 Qwen  [方式A] ChatTongyi (langchain-community)")
    print("  参考文档: https://docs.langchain.com/oss/python/integrations/chat/tongyi")
    print("  注意: qwen3.5-plus 在原生 DashScope API 报 url error，推荐用方式B")

    try:
        from langchain_community.chat_models.tongyi import ChatTongyi
    except ImportError:
        print("[SKIP] langchain-community 未安装：pip install langchain-community dashscope")
        return

    api_key = os.environ.get("DASHSCOPE_API_KEY", "")
    model   = os.environ.get("QWEN_MODEL", "qwen3.5-plus")
    if not api_key:
        print("[SKIP] 未配置 DASHSCOPE_API_KEY")
        return

    # ChatTongyi 优先读取环境变量 DASHSCOPE_API_KEY
    os.environ["DASHSCOPE_API_KEY"] = api_key

    llm = ChatTongyi(
        model=model,
        streaming=False,
        temperature=0,
        max_tokens=512,
    )

    # A-1 基础调用
    subsection("A-1  基础调用 invoke()")
    resp = llm.invoke([HumanMessage("简述一下 LangChain 的核心概念，两句话")])
    dump_ai_message(resp, "ChatTongyi invoke()")

    # A-2 流式输出
    subsection("A-2  流式输出 stream()")
    print("  [token stream]")
    llm_stream = ChatTongyi(model=model, streaming=True, temperature=0)
    full: AIMessageChunk | None = None
    for chunk in llm_stream.stream([HumanMessage("什么是向量数据库？两句话")]):
        print(chunk.content, end="", flush=True)
        full = chunk if full is None else full + chunk
    print()
    dump_chunk_summary(full, "ChatTongyi stream()")

    # A-3 函数调用
    subsection("A-3  函数调用 bind_tools() invoke()")
    llm_tools = llm.bind_tools(TOOLS)
    resp_tc = llm_tools.invoke("帮我查询 2024年1月 的销售额，并获取前 5 名商品")
    dump_ai_message(resp_tc, "ChatTongyi bind_tools() invoke()")

    # A-4 流式函数调用
    subsection("A-4  流式函数调用 bind_tools() stream()")
    print("  [tool_call_chunk stream]")
    llm_stream_tools = ChatTongyi(model=model, streaming=True, temperature=0).bind_tools(TOOLS)
    gathered: AIMessageChunk | None = None
    for chunk in llm_stream_tools.stream("查询 2024年9月 销售额"):
        gathered = chunk if gathered is None else gathered + chunk
        if chunk.tool_call_chunks:
            print(f"  chunk.tool_call_chunks = {chunk.tool_call_chunks}")
    dump_chunk_summary(gathered, "ChatTongyi bind_tools() stream()")


def test_qwen_openai_compat() -> None:
    """方式 B — ChatOpenAI + DashScope OpenAI 兼容接口"""
    section("3-B. 阿里云百炼 Qwen  [方式B] ChatOpenAI + DashScope compatible endpoint")
    print("  说明：阿里云百炼兼容 OpenAI 接口，换 api_key/base_url 即可直接迁移 OpenAI 代码")

    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        print("[SKIP] langchain-openai 未安装")
        return

    api_key  = os.environ.get("DASHSCOPE_API_KEY", "")
    base_url = os.environ.get("DASHSCOPE_BASE_URL",
                              "https://dashscope.aliyuncs.com/compatible-mode/v1")
    model    = os.environ.get("QWEN_MODEL", "qwen3.5-plus")
    if not api_key:
        print("[SKIP] 未配置 DASHSCOPE_API_KEY")
        return

    llm = ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url=base_url,
        temperature=0,
        max_tokens=512,
        # Qwen3 系列默认开启思考模式，传 extra_body 关闭以节省 token
        extra_body={"enable_thinking": False},
    )

    # B-1 基础调用
    subsection("B-1  基础调用 invoke()")
    resp = llm.invoke([HumanMessage("简述一下 LangChain 的核心概念，两句话")])
    dump_ai_message(resp, "Qwen(OpenAI compat) invoke()")

    # B-2 流式输出
    subsection("B-2  流式输出 stream()")
    print("  [token stream]")
    full: AIMessageChunk | None = None
    for chunk in llm.stream("什么是向量数据库？两句话"):
        print(chunk.content, end="", flush=True)
        full = chunk if full is None else full + chunk
    print()
    dump_chunk_summary(full, "Qwen(OpenAI compat) stream()")

    # B-3 函数调用
    subsection("B-3  函数调用 bind_tools() invoke()")
    llm_tools = llm.bind_tools(TOOLS)
    resp_tc = llm_tools.invoke("帮我查询 2024年1月 的销售额，并获取前 5 名商品")
    dump_ai_message(resp_tc, "Qwen(OpenAI compat) bind_tools() invoke()")

    # B-4 流式函数调用
    subsection("B-4  流式函数调用 bind_tools() stream()")
    print("  [tool_call_chunk stream]")
    gathered: AIMessageChunk | None = None
    for chunk in llm_tools.stream("查询 2024年9月 销售额"):
        gathered = chunk if gathered is None else gathered + chunk
        if chunk.tool_call_chunks:
            print(f"  chunk.tool_call_chunks = {chunk.tool_call_chunks}")
    dump_chunk_summary(gathered, "Qwen(OpenAI compat) bind_tools() stream()")


# =============================================================================
# 4. DashScope Embeddings  —  text-embedding-v4
#
#   方案（推荐）: OpenAIEmbeddings + DashScope 兼容接口
#      与 ChatOpenAI 同一套 base_url，统一管理，无需原生 DashScope SDK
#      关键: tiktoken_enabled=False（DashScope 接受原始字符串，不接受 token IDs）
#
#   备用方案: DashScopeEmbeddings（langchain-community）
#      使用原生 DashScope SDK，可能因网络/模型名问题失败
# =============================================================================

def test_dashscope_embeddings() -> None:
    section("4. DashScope Embeddings  (OpenAIEmbeddings + compatible endpoint)")
    print("  模型: text-embedding-v4  dim=1024")
    print("  接口: DashScope OpenAI 兼容接口（与 ChatOpenAI 共用 base_url）")
    print("  注意: 必须设 tiktoken_enabled=False，否则 DashScope 报参数错误")

    try:
        from langchain_openai import OpenAIEmbeddings
    except ImportError:
        print("[SKIP] langchain-openai 未安装")
        return

    api_key  = os.environ.get("DASHSCOPE_API_KEY", "")
    base_url = os.environ.get("DASHSCOPE_BASE_URL",
                              "https://dashscope.aliyuncs.com/compatible-mode/v1")
    model    = os.environ.get("EMBEDDING_MODEL", "text-embedding-v4")
    if not api_key:
        print("[SKIP] 未配置 DASHSCOPE_API_KEY")
        return

    embeddings = OpenAIEmbeddings(
        model=model,
        api_key=api_key,
        base_url=base_url,
        tiktoken_enabled=False,           # 必须关闭，DashScope 接受原始字符串
        check_embedding_ctx_length=False, # 关闭长度检查（避免 tiktoken 切分）
    )

    # 4-A 单文本
    subsection("4-A  单文本 embed_query()")
    text = "2024年电商平台的月均 GMV 是多少？"
    vec = embeddings.embed_query(text)
    print(f"  input           : {text!r}")
    print(f"  return type     : {type(vec).__name__}[{type(vec[0]).__name__}]")
    print(f"  dimension       : {len(vec)}")
    print(f"  vector[:6]      : {[round(v, 6) for v in vec[:6]]}")

    # 4-B 批量文本
    subsection("4-B  批量文本 embed_documents()")
    docs = [
        "订单表包含 order_id, user_id, amount, created_at 字段",
        "商品表包含 product_id, name, category, price 字段",
        "用户表包含 user_id, username, email, register_at 字段",
    ]
    vecs = embeddings.embed_documents(docs)
    print(f"  doc count       : {len(vecs)}")
    for i, (doc, v) in enumerate(zip(docs, vecs)):
        print(f"  doc[{i}] dim={len(v)}  text={doc[:35]!r}")

    # 4-C 余弦相似度验证
    subsection("4-C  余弦相似度验证（语义检索效果）")

    def cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na  = math.sqrt(sum(x ** 2 for x in a))
        nb  = math.sqrt(sum(x ** 2 for x in b))
        return dot / (na * nb) if na and nb else 0.0

    q_vec = embeddings.embed_query("查询用户信息")
    print(f"  query: '查询用户信息'")
    for i, (doc, dv) in enumerate(zip(docs, vecs)):
        sim = cosine(q_vec, dv)
        mark = " <-- 最相关" if i == 2 else ""
        print(f"  sim(query, doc[{i}]) = {sim:.4f}  | {doc[:35]!r}{mark}")


# =============================================================================
# 5. 字段结构速查表（文档整理，供 Phase-2 编码参考）
# =============================================================================

def print_field_reference() -> None:
    section("5. 返回字段结构速查（Phase-2 编码参考）")
    print("""
AIMessage（invoke() 返回）
--------------------------
  .id                 str   消息唯一 ID
  .content            str   文本内容（tool_calls 时通常为空字符串）
  .tool_calls         list  已解析的工具调用列表，每条：
    - name            str   工具名称
    - args            dict  参数字典（已 JSON 解析）
    - id              str   调用 ID（与 ToolMessage.tool_call_id 对应）
    - type            str   固定值 'tool_call'
  .additional_kwargs  dict  原始 API 额外字段（含 tool_calls 原始结构）
  .response_metadata  dict  模型元数据（各厂商字段名略有差异，见下表）
  .usage_metadata     dict  标准化 token 统计（LangChain 统一格式）
    - input_tokens    int
    - output_tokens   int
    - total_tokens    int

AIMessageChunk（stream() 每个 chunk）
--------------------------------------
  .content            str   本 chunk 文本片段
  .tool_call_chunks   list  本 chunk 工具调用片段，每条：
    - name            str|None  首个 chunk 有值，后续为 None
    - args            str       JSON 字符串片段（需累积拼接）
    - id              str|None  首个 chunk 有值
    - index           int       多工具并行时的索引
    - type            str       固定值 'tool_call_chunk'
  .response_metadata  dict  仅最后一个 chunk 携带（含 finish_reason）
  .usage_metadata     dict  仅最后一个 chunk 携带（含 token 使用量）
  累积方式: full = chunk1 + chunk2 + ...
            full.tool_calls  → 完整解析后的工具调用（同 AIMessage）

response_metadata 各厂商差异
------------------------------
  DeepSeek          finish_reason / model_name / model_provider / token_usage
                    (prompt_tokens, completion_tokens, total_tokens)
  OpenAI            finish_reason / model_name / model_provider / token_usage
                    (prompt_tokens, completion_tokens, total_tokens)
  Qwen ChatTongyi   finish_reason / model_name / request_id /
                    token_usage(input_tokens, output_tokens, total_tokens)
  Qwen OpenAI-compat finish_reason / model_name / model_provider / token_usage
                    (字段结构与 OpenAI 相同)

Qwen 两种接入方式对比
---------------------
  方式                   包                      model 参数示例        特点
  ChatTongyi             langchain-community     qwen3.5-plus         原生 DashScope SDK，
                                                                      支持 result_format
                                                                      等特有参数
  ChatOpenAI (compat)    langchain-openai        qwen3.5-plus         兼容 OpenAI 接口，
                         + DashScope base_url                         代码与 OpenAI 统一，
                                                                      enable_thinking 参数
                                                                      通过 extra_body 传递

OpenAIEmbeddings（DashScope 兼容接口）embed_query() 返回
---------------------------------------------------------
  接口: OpenAIEmbeddings + DashScope base_url（tiktoken_enabled=False）
  type            list[float]
  text-embedding-v4  dim = 1024
  text-embedding-v3  dim = 1024（可配置 1024/768/512）

  DashScopeEmbeddings（原生 SDK，备用）
    注意: 需要原生 API 网络可达，qwen3.5-plus 类模型仅兼容接口可用
""")


# =============================================================================
# 主入口
# =============================================================================

def main() -> None:
    print(f"\n{SEP2}")
    print("  LLM Provider 接入测试 -- DeepSeek / OpenAI / Qwen + DashScope Embedding")
    print(f"{SEP2}")

    tasks = [
        ("DeepSeek",                  test_deepseek),
        ("OpenAI (proxy)",            test_openai),
        ("Qwen [A] ChatTongyi",       test_qwen_tongyi),
        ("Qwen [B] OpenAI-compat",    test_qwen_openai_compat),
        ("DashScope Embed",           test_dashscope_embeddings),
        ("Field Reference",           print_field_reference),
    ]

    results: dict[str, str] = {}
    for name, fn in tasks:
        try:
            fn()
            results[name] = "PASS"
        except Exception as e:
            results[name] = f"FAIL: {e}"
            import traceback
            traceback.print_exc()

    section("测试结果汇总")
    for name, status in results.items():
        flag = "[OK]" if status == "PASS" else "[!!]"
        print(f"  {flag}  {name:<22}  {status}")


if __name__ == "__main__":
    main()
