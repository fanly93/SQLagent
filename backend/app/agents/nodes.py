"""Agent 节点实现 — LangGraph 工作流各节点的具体逻辑。

节点列表：
- load_context:    加载会话历史 + 检索相关 Schema
- generate_sql:    SQL 生成（LLM + tools）；若 LLM 判断无需查询数据库则直接返回文本
- direct_answer:   非数据查询时直接推送 LLM 的文字回答
- validate_sql:    SQL 安全校验
- execute_sql_node:执行查询
- fix_sql:         SQL 修复（错误回传 LLM）
- interpret_result:结果解读 + 图表配置生成
"""
import logging
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agents.prompts import build_fix_prompt, build_system_prompt
from app.agents.state import AgentState
from app.agents.tools import AGENT_TOOLS, generate_chart
from app.core.llm import get_llm
from app.rag.faiss_store import search_schema, index_exists
from app.security.sql_validator import validate_sql, SQLValidationError

logger = logging.getLogger(__name__)

MAX_RETRY = 3


# ── 工具函数：SSE 事件构造 ────────────────────────────────────────────────────

def _sse(event_type: str, data: dict) -> dict:
    return {"type": event_type, "data": data}


def _get_provider(state: AgentState) -> str | None:
    """从 state 中取出 llm_provider（可为 None，由 get_llm 使用默认值）。"""
    return state.get("llm_provider")


# ── 节点 1：加载上下文 ────────────────────────────────────────────────────────

async def load_context(state: AgentState) -> dict:
    """加载会话历史 + FAISS 检索相关 Schema。"""
    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "load_context", "message": "正在加载上下文和数据库结构..."}))

    datasource_id = state["datasource_id"]
    question = state["question"]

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


# ── 节点 2：SQL 生成 / 意图识别 ───────────────────────────────────────────────

async def generate_sql(state: AgentState) -> dict:
    """调用 LLM + function calling 生成 SQL。
    
    若 LLM 判断问题不需要查询数据库（返回纯文本，无 tool_calls），
    则设置 is_data_query=False、direct_answer=响应内容，跳过 SQL 流程。
    """
    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "sql_generation", "message": "正在分析问题..."}))

    provider = _get_provider(state)
    llm = get_llm(provider=provider, temperature=0, max_tokens=2048)
    llm_with_tools = llm.bind_tools(AGENT_TOOLS)

    history_messages = state.get("messages", [])
    recent_history = history_messages[-20:] if len(history_messages) > 20 else history_messages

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

    tokens = 0
    if response.usage_metadata:
        tokens = response.usage_metadata.get("total_tokens", 0)

    # ── 判断是否为数据查询 ──────────────────────────────────────────────────

    sql = ""
    has_execute_sql_call = False

    if response.tool_calls:
        for tc in response.tool_calls:
            if tc["name"] == "execute_sql":
                sql = tc["args"].get("sql", "")
                has_execute_sql_call = True
                events.append(_sse("sql", {"sql": sql}))
                break

    if not has_execute_sql_call:
        # LLM 选择直接回答（非数据查询）
        direct_text = response.content if isinstance(response.content, str) else ""
        events.append(_sse("thinking", {
            "step": "direct_answer",
            "message": "问题不涉及数据库查询，直接回答",
        }))
        return {
            "messages": [HumanMessage(content=state["question"]), response],
            "sql": "",
            "is_data_query": False,
            "direct_answer": direct_text,
            "total_tokens": state.get("total_tokens", 0) + tokens,
            "sse_events": events,
            "error": None,
        }

    # 是数据查询
    events.append(_sse("thinking", {"step": "sql_generation", "message": "SQL 已生成，正在校验..."}))
    return {
        "messages": [HumanMessage(content=state["question"]), response],
        "sql": sql,
        "is_data_query": True,
        "direct_answer": "",
        "total_tokens": state.get("total_tokens", 0) + tokens,
        "sse_events": events,
        "error": None,
    }


# ── 节点 2b：直接回答（非数据查询） ──────────────────────────────────────────

async def direct_answer(state: AgentState) -> dict:
    """推送 LLM 直接给出的文字回答，不涉及任何 SQL 操作。"""
    events = state.get("sse_events", [])
    text = state.get("direct_answer", "")

    if text:
        events.append(_sse("text", {"content": text}))
    else:
        events.append(_sse("text", {"content": "好的，请问有什么数据分析方面的问题需要帮助？"}))

    return {"sse_events": events}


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
        async with AsyncSessionLocal() as session:
            ds = await session.get(Datasource, datasource_id)
            if not ds:
                raise ValueError(f"数据源不存在: {datasource_id}")

        decrypt_password(ds.password)  # 验证密码可解密
        engine = await pool_manager.get_engine(
            datasource_id=ds.id,
            host=ds.host,
            port=ds.port,
            username=ds.username,
            encrypted_password=ds.password,
            database_name=ds.database_name,
        )

        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker

        AsyncSession_factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with AsyncSession_factory() as db_session:
            result = await asyncio.wait_for(
                db_session.execute(text(sql)),
                timeout=30.0
            )
            rows = result.fetchmany(1000)
            columns = list(result.keys())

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

    provider = _get_provider(state)
    llm = get_llm(provider=provider, temperature=0, max_tokens=2048)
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

INTERPRET_PROMPT = """你是专业的数据分析师。根据以下 SQL 查询结果，用 2-4 句中文简洁解读数据要点。
不要复述字段名，直接说明数据表达的业务含义和关键发现。

查询问题: {question}
SQL 语句: {sql}
查询结果（前10行）:
{result_preview}
"""

CHART_FORCE_PROMPT = """现在请为上述查询结果调用 generate_chart 工具生成 ECharts 可视化配置。

数据行数: {row_count}
数据列数: {col_count}

图表选择规则（必须选一种）：
- 时间/日期序列、趋势分析 → line（折线图）
- 分类对比、排名、单值对比 → bar（柱状图）
- 占比、构成分析（<= 8 个分类） → pie（饼图）
- 超过 8 行的通用数据 → bar（柱状图）
- 单行单值结果 → bar（单柱）

要求：
- 图表标题用中文，简洁描述数据含义
- 坐标轴标签使用中文（与查询结果的中文列名一致）
- 金额类数据保留2位小数，百分比加 % 符号
- 必须调用 generate_chart 工具，不要只输出文字
"""


async def interpret_result(state: AgentState) -> dict:
    """两阶段解读：① 文字解读（不带工具）→ ② 强制生成图表（带 generate_chart 工具）。

    两阶段分开调用的原因：当 LLM 同时拥有文字输出和工具调用能力时，
    部分模型（DeepSeek/Qwen）会选择只输出文字而跳过工具调用。
    分开调用确保图表工具一定被触发。
    """
    events = state.get("sse_events", [])
    events.append(_sse("thinking", {"step": "interpreting", "message": "正在分析查询结果..."}))

    provider = _get_provider(state)
    result_preview = state.get("sql_result", "")[:2000]
    total_tokens = state.get("total_tokens", 0)

    # ── 阶段 1：纯文字解读（不绑定任何工具）─────────────────────────────────
    llm_text = get_llm(provider=provider, temperature=0.3, max_tokens=512)
    interpret_prompt = INTERPRET_PROMPT.format(
        question=state["question"],
        sql=state.get("sql", ""),
        result_preview=result_preview,
    )

    text_response: AIMessage = await llm_text.ainvoke([
        SystemMessage(content="你是专业的数据分析师，负责解读 SQL 查询结果。"),
        HumanMessage(content=interpret_prompt),
    ])

    if text_response.usage_metadata:
        total_tokens += text_response.usage_metadata.get("total_tokens", 0)

    text_content = text_response.content if isinstance(text_response.content, str) else ""
    if text_content:
        events.append(_sse("text", {"content": text_content}))

    # ── 阶段 2：强制生成图表配置 ──────────────────────────────────────────────
    # 解析行列数用于提示
    row_count = 0
    col_count = 0
    try:
        import ast
        rows_data = ast.literal_eval(result_preview)
        if isinstance(rows_data, list) and rows_data:
            row_count = len(rows_data)
            col_count = len(rows_data[0]) if isinstance(rows_data[0], tuple) else 1
    except Exception:
        pass

    llm_chart = get_llm(provider=provider, temperature=0, max_tokens=1024)
    llm_chart_tools = llm_chart.bind_tools([generate_chart])

    chart_force_prompt = CHART_FORCE_PROMPT.format(
        row_count=row_count,
        col_count=col_count,
    )

    chart_response: AIMessage = await llm_chart_tools.ainvoke([
        SystemMessage(content="你是数据可视化专家。你必须调用 generate_chart 工具来生成图表，不要只输出文字。"),
        HumanMessage(content=f"问题：{state['question']}\nSQL：{state.get('sql','')}\n结果：{result_preview[:1000]}"),
        HumanMessage(content=chart_force_prompt),
    ])

    if chart_response.usage_metadata:
        total_tokens += chart_response.usage_metadata.get("total_tokens", 0)

    chart_config = None
    if chart_response.tool_calls:
        for tc in chart_response.tool_calls:
            if tc["name"] == "generate_chart":
                chart_type = tc["args"].get("chart_type", "bar")
                echarts_option = tc["args"].get("echarts_option", {})
                chart_config = {"type": chart_type, "option": echarts_option}
                events.append(_sse("chart", chart_config))
                break

    # 若 LLM 仍未调用工具（兜底：记录日志，不报错）
    if not chart_config:
        logger.warning(
            "interpret_result: LLM 未生成图表配置 | question=%s | response=%s",
            state["question"],
            chart_response.content,
        )

    return {
        "chart_config": chart_config,
        "total_tokens": total_tokens,
        "sse_events": events,
        "messages": [text_response, chart_response],
    }


# ── 条件路由函数 ──────────────────────────────────────────────────────────────

def route_after_generate(state: AgentState) -> str:
    """generate_sql 后路由：数据查询 → validate_sql；直接回答 → direct_answer。"""
    if not state.get("is_data_query", True):
        return "direct_answer"
    return "validate_sql"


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
    lines = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            lines.append(f"用户: {msg.content}")
        elif isinstance(msg, AIMessage) and msg.content:
            lines.append(f"助手: {msg.content}")
    return "\n".join(lines) if lines else ""


def _serialize_value(v: Any) -> Any:
    import decimal
    import datetime

    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return v


# 抑制未使用的 import 警告（tools 中的 execute_sql、ToolMessage、json 在其他场景会用）
__all__ = [
    "load_context", "generate_sql", "direct_answer",
    "validate_sql_node", "execute_sql_node", "fix_sql", "interpret_result",
    "route_after_generate", "route_after_validation", "route_after_execution",
]
