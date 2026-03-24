"""LangGraph 工作流定义 — 编排 Agent 节点、边和条件路由。

工作流图：
    start → load_context → generate_sql
                               ↓（is_data_query=True）  ↓（is_data_query=False）
                          validate_sql              direct_answer → end
                               ↓（通过）  ↓（失败，retry<3）
                           execute_sql ←── fix_sql ←──────────────────┘
                               ↓（成功）      ↑（执行失败，retry<3）
                          interpret_result → end
                               ↓（超限失败）
                           end_with_error → end
"""
import logging
from typing import AsyncGenerator, Any

from langgraph.graph import StateGraph, END

from app.agents.nodes import (
    load_context,
    generate_sql,
    direct_answer,
    validate_sql_node,
    execute_sql_node,
    fix_sql,
    interpret_result,
    route_after_generate,
    route_after_validation,
    route_after_execution,
)
from app.agents.state import AgentState

logger = logging.getLogger(__name__)


def _end_with_error(state: AgentState) -> dict:
    """超过最大重试次数时的终止节点。"""
    events = state.get("sse_events", [])
    events.append({
        "type": "error",
        "data": {
            "message": state.get("error", "SQL 生成/执行失败，已达最大重试次数"),
            "code": "MAX_RETRY_EXCEEDED",
        },
    })
    return {"sse_events": events}


def build_graph() -> StateGraph:
    """构建并编译 LangGraph 工作流。"""
    builder = StateGraph(AgentState)

    # 注册节点
    builder.add_node("load_context", load_context)
    builder.add_node("generate_sql", generate_sql)
    builder.add_node("direct_answer", direct_answer)   # 非数据查询直接回答
    builder.add_node("validate_sql", validate_sql_node)
    builder.add_node("execute_sql", execute_sql_node)
    builder.add_node("fix_sql", fix_sql)
    builder.add_node("interpret_result", interpret_result)
    builder.add_node("end_with_error", _end_with_error)

    # 设置入口
    builder.set_entry_point("load_context")

    # 顺序边
    builder.add_edge("load_context", "generate_sql")

    # ★ generate_sql 后条件路由：数据查询 vs 直接回答
    builder.add_conditional_edges(
        "generate_sql",
        route_after_generate,
        {
            "validate_sql": "validate_sql",
            "direct_answer": "direct_answer",
        },
    )

    # direct_answer 直接结束
    builder.add_edge("direct_answer", END)

    # 条件边：校验后
    builder.add_conditional_edges(
        "validate_sql",
        route_after_validation,
        {
            "execute_sql": "execute_sql",
            "fix_sql": "fix_sql",
            "end_with_error": "end_with_error",
        },
    )

    # fix_sql 后重新校验
    builder.add_edge("fix_sql", "validate_sql")

    # 条件边：执行后
    builder.add_conditional_edges(
        "execute_sql",
        route_after_execution,
        {
            "interpret_result": "interpret_result",
            "fix_sql": "fix_sql",
            "end_with_error": "end_with_error",
        },
    )

    # 终止节点
    builder.add_edge("interpret_result", END)
    builder.add_edge("end_with_error", END)

    return builder.compile()


# 全局编译好的图（懒加载单例）
_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph()
    return _compiled_graph


async def run_agent(
    question: str,
    datasource_id: str,
    conversation_id: str,
    history_messages: list | None = None,
    llm_provider: str | None = None,
) -> AsyncGenerator[dict[str, Any], None]:
    """运行 Agent 工作流，异步生成 SSE 事件。

    Args:
        question: 用户自然语言问题
        datasource_id: 当前活跃数据源 ID
        conversation_id: 当前会话 ID
        history_messages: 会话历史消息列表（LangChain BaseMessage 格式）
        llm_provider: LLM 供应商（"deepseek" | "qwen" | "openai" | None=默认）

    Yields:
        SSE 事件字典 {"type": str, "data": dict}
    """
    graph = get_graph()

    initial_state: AgentState = {
        "messages": history_messages or [],
        "datasource_id": datasource_id,
        "conversation_id": conversation_id,
        "question": question,
        "llm_provider": llm_provider,
        "schema_context": "",
        "sql": "",
        "sql_result": "",
        "chart_config": None,
        "error": None,
        "retry_count": 0,
        "total_tokens": 0,
        "sse_events": [],
        "is_data_query": True,
        "direct_answer": "",
    }

    emitted_count = 0
    final_state = None

    async for state_snapshot in graph.astream(initial_state):
        for node_name, node_output in state_snapshot.items():
            if isinstance(node_output, dict):
                sse_events = node_output.get("sse_events", [])
                new_events = sse_events[emitted_count:]
                for event in new_events:
                    yield event
                emitted_count = len(sse_events)
                final_state = node_output

    total_tokens = (final_state or {}).get("total_tokens", 0)
    yield {"type": "done", "data": {"total_tokens": total_tokens}}
