"""Agent 工具定义 — execute_sql / generate_chart。

这些工具由 LLM 通过 function calling 调用。
"""
import json
import logging
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)


@tool
def execute_sql(sql: str) -> str:
    """执行 MySQL SELECT 查询语句，返回查询结果。

    Args:
        sql: 要执行的 MySQL SELECT 语句

    Returns:
        查询结果字符串（行数据），出错时返回 "Error: ..." 前缀的错误描述
    """
    # 实际执行在 nodes.py 的 Executor 节点中处理，此处仅定义工具 schema
    return f"[execute_sql 工具占位 — 实际执行在 Executor 节点中处理] sql={sql}"


@tool
def generate_chart(chart_type: str, echarts_option: dict) -> str:
    """生成 ECharts 图表配置。

    Args:
        chart_type: 图表类型，可选 "bar" | "line" | "pie"
        echarts_option: 完整的 ECharts option 对象（含 title/xAxis/yAxis/series 等）

    Returns:
        JSON 字符串形式的图表配置
    """
    return json.dumps({
        "type": chart_type,
        "option": echarts_option,
    }, ensure_ascii=False)


# 工具列表（供 LLM bind_tools 使用）
AGENT_TOOLS = [execute_sql, generate_chart]
