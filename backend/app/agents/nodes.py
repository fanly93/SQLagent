"""Agent 节点实现 — LangGraph 工作流各节点的具体逻辑。

节点列表：
- load_context: 加载会话历史 + 检索相关 Schema
- generate_sql: SQL 生成（LLM + tools）
- validate_sql: SQL 安全校验
- execute_sql_node: 执行查询
- fix_sql: SQL 修复（错误回传 LLM）
- interpret_result: 结果解读 + 图表配置生成
"""
import json
import logging
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agents.prompts import build_fix_prompt, build_system_prompt, CHART_GENERATION_PROMPT
from app.agents.state import AgentState
from app.agents.tools import AGENT_TOOLS, execute_sql, generate_chart
from app.core.llm import get_llm
from app.rag.faiss_store import search_schema, index_exists
from app.security.sql_validator import validate_sql, SQLValidationError

logger = logging.getLogger(__name__)

MAX_RETRY = 3


# ── 工具函数：SSE 事件构造 ────────────────────────────────────────────────────

def _sse(event_type: str, data: dict) -> dict:
    return {"type": event_type, "data": data}


# ── 节点 1：加载上下文 ────────────────────────────────────────────────────────

async def load_context(state: AgentState) -> dict:
    """加载会话历史 + FAISS 检索相关 Schema。"""
    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "load_context", "message": "正在加载上下文和数据库结构..."}))

    datasource_id = state["datasource_id"]
    question = state["question"]

    # 检索相关 Schema
    schema_context = ""
    if index_exists(datasource_id):
        schema_docs = await search_schema(datasource_id, question, k=5)
        schema_context = "\n\n---\n\n".join(
            f"# 表: {doc['metadata'].get('table', '未知')}\n{doc['text']}"
            for doc in schema_docs
        )
        events.append(_sse("thinking", {
            "step": "schema_retrieved",
            "message": f"已检索到 {len(schema_docs)} 个相关表结构",
        }))
    else:
        logger.warning("FAISS 索引不存在，跳过 Schema 检索: datasource_id=%s", datasource_id)
        events.append(_sse("thinking", {
            "step": "schema_missing",
            "message": "Schema 索引尚未构建，将使用全量表结构",
        }))

    return {
        "schema_context": schema_context,
        "sse_events": events,
    }


# ── 节点 2：SQL 生成 ──────────────────────────────────────────────────────────

async def generate_sql(state: AgentState) -> dict:
    """调用 LLM + function calling 生成 SQL。"""
    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "sql_generation", "message": "正在生成 SQL 查询..."}))

    llm = get_llm(temperature=0, max_tokens=2048)
    llm_with_tools = llm.bind_tools(AGENT_TOOLS)

    # 构建消息
    history_messages = state.get("messages", [])
    # 取最近 10 轮对话历史（user+assistant 各算 1 条）
    recent_history = history_messages[-20:] if len(history_messages) > 20 else history_messages

    # 格式化对话历史为文本
    chat_history_text = _format_chat_history(recent_history)
    system_content = build_system_prompt(
        schema_context=state.get("schema_context", ""),
        chat_history=chat_history_text,
    )

    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=state["question"]),
    ]

    response: AIMessage = await llm_with_tools.ainvoke(messages)

    # 统计 token
    tokens = 0
    if response.usage_metadata:
        tokens = response.usage_metadata.get("total_tokens", 0)

    # 提取 SQL（从 tool_calls 中获取）
    sql = ""
    if response.tool_calls:
        for tc in response.tool_calls:
            if tc["name"] == "execute_sql":
                sql = tc["args"].get("sql", "")
                events.append(_sse("sql", {"sql": sql}))
                break

    return {
        "messages": [HumanMessage(content=state["question"]), response],
        "sql": sql,
        "total_tokens": state.get("total_tokens", 0) + tokens,
        "sse_events": events,
        "error": None,
    }


# ── 节点 3：SQL 校验 ──────────────────────────────────────────────────────────

async def validate_sql_node(state: AgentState) -> dict:
    """安全校验 SQL（仅允许 SELECT，防注入）。"""
    sql = state.get("sql", "")
    events = state.get("sse_events", [])

    if not sql:
        events.append(_sse("thinking", {"step": "validation_failed", "message": "LLM 未生成 SQL，尝试修复..."}))
        return {"error": "LLM 未生成有效的 SQL 语句", "sse_events": events}

    try:
        validated_sql = validate_sql(sql)
        events.append(_sse("thinking", {"step": "validation_passed", "message": "SQL 安全校验通过"}))
        return {"sql": validated_sql, "error": None, "sse_events": events}
    except SQLValidationError as e:
        events.append(_sse("thinking", {
            "step": "validation_failed",
            "message": f"SQL 安全校验失败: {e}",
        }))
        return {"error": str(e), "sse_events": events}


# ── 节点 4：SQL 执行 ──────────────────────────────────────────────────────────

async def execute_sql_node(state: AgentState) -> dict:
    """执行 SQL 查询，通过 ConnectionPoolManager 获取目标数据源连接。"""
    from app.core.connection_manager import pool_manager
    from app.core.database import AsyncSessionLocal
    from app.models.datasource import Datasource
    from app.core.encryption import decrypt_password
    import asyncio

    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "executing_sql", "message": "正在执行查询..."}))

    sql = state["sql"]
    datasource_id = state["datasource_id"]

    try:
        # 获取数据源连接信息
        async with AsyncSessionLocal() as session:
            ds = await session.get(Datasource, datasource_id)
            if not ds:
                raise ValueError(f"数据源不存在: {datasource_id}")

        plain_pw = decrypt_password(ds.password)
        engine = await pool_manager.get_engine(
            datasource_id=ds.id,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            encrypted_password=ds.password,
            database_name=ds.database_name,
        )

        # 异步执行查询
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker

        AsyncSession_factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with AsyncSession_factory() as db_session:
            result = await asyncio.wait_for(
                db_session.execute(text(sql)),
                timeout=30.0
            )
            rows = result.fetchmany(1000)  # 最多 1000 行
            columns = list(result.keys())

        # 格式化结果
        formatted_rows = [[_serialize_value(v) for v in row] for row in rows]
        result_str = str([(tuple(row)) for row in formatted_rows])

        events.append(_sse("data", {
            "columns": columns,
            "rows": formatted_rows,
        }))

        return {
            "sql_result": result_str,
            "error": None,
            "sse_events": events,
        }

    except asyncio.TimeoutError:
        error_msg = "SQL 查询超时（超过 30 秒）"
        events.append(_sse("thinking", {"step": "execution_timeout", "message": error_msg}))
        return {"error": error_msg, "sql_result": "", "sse_events": events}
    except Exception as e:
        error_msg = f"SQL 执行错误: {e}"
        logger.warning("SQL 执行失败: %s | sql=%s", e, sql)
        events.append(_sse("thinking", {"step": "execution_failed", "message": error_msg}))
        return {"error": error_msg, "sql_result": "", "sse_events": events}


# ── 节点 5：SQL 修复 ──────────────────────────────────────────────────────────

async def fix_sql(state: AgentState) -> dict:
    """将错误回传 LLM，重新生成 SQL（最多重试 MAX_RETRY 次）。"""
    events = state.get("sse_events", [])
    retry_count = state.get("retry_count", 0) + 1
    events.append(_sse("thinking", {
        "step": "fixing_sql",
        "message": f"正在修复 SQL（第 {retry_count} 次尝试）...",
    }))

    llm = get_llm(temperature=0, max_tokens=2048)
    llm_with_tools = llm.bind_tools(AGENT_TOOLS)

    fix_prompt = build_fix_prompt(
        question=state["question"],
        schema_context=state.get("schema_context", ""),
        bad_sql=state.get("sql", ""),
        error_message=state.get("error", "未知错误"),
    )

    response: AIMessage = await llm_with_tools.ainvoke([
        SystemMessage(content="你是 SQL 专家，负责修复有问题的 MySQL 查询语句。"),
        HumanMessage(content=fix_prompt),
    ])

    tokens = response.usage_metadata.get("total_tokens", 0) if response.usage_metadata else 0
    sql = ""
    if response.tool_calls:
        for tc in response.tool_calls:
            if tc["name"] == "execute_sql":
                sql = tc["args"].get("sql", "")
                events.append(_sse("sql", {"sql": sql}))
                break

    return {
        "sql": sql,
        "retry_count": retry_count,
        "total_tokens": state.get("total_tokens", 0) + tokens,
        "sse_events": events,
        "error": None,
    }


# ── 节点 6：结果解读 ──────────────────────────────────────────────────────────

async def interpret_result(state: AgentState) -> dict:
    """调用 LLM 解读查询结果，并生成 ECharts 图表配置（流式输出）。"""
    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "interpreting", "message": "正在分析查询结果..."}))

    llm = get_llm(temperature=0.3, max_tokens=1024)
    llm_with_tools = llm.bind_tools([generate_chart])

    # 构建解读 Prompt
    result_preview = state.get("sql_result", "")[:2000]  # 截取前 2000 字符
    chart_prompt = CHART_GENERATION_PROMPT.format(
        question=state["question"],
        sql=state.get("sql", ""),
        result_preview=result_preview,
    )

    response: AIMessage = await llm_with_tools.ainvoke([
        SystemMessage(content="你是专业的数据分析师，负责解读 SQL 查询结果并生成可视化配置。"),
        HumanMessage(content=chart_prompt),
    ])

    tokens = response.usage_metadata.get("total_tokens", 0) if response.usage_metadata else 0
    chart_config = None

    # 提取图表配置
    if response.tool_calls:
        for tc in response.tool_calls:
            if tc["name"] == "generate_chart":
                chart_type = tc["args"].get("chart_type", "bar")
                echarts_option = tc["args"].get("echarts_option", {})
                chart_config = {"type": chart_type, "option": echarts_option}
                events.append(_sse("chart", chart_config))

    # 文字解读（如有 content）
    if response.content:
        events.append(_sse("text", {"content": response.content}))

    return {
        "chart_config": chart_config,
        "total_tokens": state.get("total_tokens", 0) + tokens,
        "sse_events": events,
        "messages": [response],
    }


# ── 条件路由函数 ──────────────────────────────────────────────────────────────

def route_after_validation(state: AgentState) -> str:
    """校验后路由：通过 → executor；失败 → fixer（超限 → end）。"""
    if state.get("error") and state.get("retry_count", 0) >= MAX_RETRY:
        return "end_with_error"
    if state.get("error"):
        return "fix_sql"
    return "execute_sql"


def route_after_execution(state: AgentState) -> str:
    """执行后路由：成功 → interpreter；失败 → fixer（超限 → end）。"""
    if state.get("error") and state.get("retry_count", 0) >= MAX_RETRY:
        return "end_with_error"
    if state.get("error"):
        return "fix_sql"
    return "interpret_result"


# ── 工具函数 ──────────────────────────────────────────────────────────────────

def _format_chat_history(messages) -> str:
    """将 LangChain 消息列表格式化为文本（注入到 System Prompt）。"""
    lines = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            lines.append(f"用户: {msg.content}")
        elif isinstance(msg, AIMessage) and msg.content:
            lines.append(f"助手: {msg.content}")
    return "\n".join(lines) if lines else ""


def _serialize_value(v: Any) -> Any:
    """将查询结果中的特殊类型转换为 JSON 可序列化类型。"""
    import decimal
    import datetime

    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return v
