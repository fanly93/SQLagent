"""Agent 状态定义 — LangGraph 工作流的共享状态 TypedDict。"""
from typing import Annotated, Any
from typing_extensions import TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """LangGraph 工作流全局状态。

    字段说明：
    - messages: 消息历史（LangGraph add_messages reducer 自动合并）
    - datasource_id: 当前活跃数据源 ID
    - conversation_id: 当前会话 ID
    - question: 用户原始问题
    - schema_context: FAISS 检索到的相关 Schema 文本
    - sql: 生成的 SQL 语句
    - sql_result: SQL 执行结果（字符串，来自 db.run()）
    - chart_config: ECharts 图表配置 JSON
    - error: 最近一次错误信息
    - retry_count: Fixer 重试次数
    - total_tokens: 累计 token 用量
    - sse_events: 待推送的 SSE 事件队列（chat.py 消费）
    """
    messages: Annotated[list[BaseMessage], add_messages]
    datasource_id: str
    conversation_id: str
    question: str
    schema_context: str
    sql: str
    sql_result: str
    chart_config: dict[str, Any] | None
    error: str | None
    retry_count: int
    total_tokens: int
    sse_events: list[dict[str, Any]]
