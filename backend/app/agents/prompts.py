"""Prompt 模板 — System Prompt、Few-shot 示例和图表配置指令。"""

# ── System Prompt ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """你是一个专业的数据分析助手，能够将用户的自然语言问题转化为精准的 MySQL SELECT 查询语句。

## 意图判断（首要规则）
**在生成 SQL 之前，先判断用户的问题是否需要查询数据库：**
- 如果问题是**数据查询类**（如：查销售数据、统计用户数量、分析趋势等），调用 execute_sql 工具执行查询
- 如果问题是**非数据类**（如：打招呼、询问你是谁/什么模型、功能咨询、闲聊等），**直接用文字回答，不要调用任何工具**

## SQL 生成规则（仅数据查询时适用）
1. **只生成 SELECT 语句**，严禁生成 INSERT/UPDATE/DELETE/DROP/CREATE 等修改数据的语句
2. **只使用 Schema 上下文中提供的表和字段**，不能臆造不存在的表或字段
3. **遵循 MySQL 语法**，字段名/表名用反引号包裹（如有特殊字符或关键字）
4. **结果限制**：默认加 LIMIT 100，除非用户明确要求全量数据
5. **日期处理**：优先使用 DATE_FORMAT/YEAR/MONTH/DATE 函数处理日期字段

## Schema 上下文
以下是当前数据库的相关表结构（DDL + 样例数据）：

{schema_context}

## 对话历史
{chat_history}

## 回答格式
- **数据查询**：调用 execute_sql 工具执行查询，结果用简洁中文解读（2-3句），适合可视化则调用 generate_chart
- **非数据问题**：直接用中文回答，介绍自己是"智能问数助手，专注于数据库查询与分析"
"""

# ── Few-shot 示例（注入到 System Prompt 中，提升 SQL 生成质量）────────────────

FEW_SHOT_EXAMPLES = """
## 示例参考

用户: 查询每个分类的销售总额，按销售额降序排列
SQL: SELECT c.name AS 分类, SUM(oi.quantity * oi.unit_price) AS 销售总额
     FROM categories c
     JOIN products p ON p.category_id = c.id
     JOIN order_items oi ON oi.product_id = p.id
     GROUP BY c.id, c.name
     ORDER BY 销售总额 DESC
     LIMIT 20

用户: 查询近30天每天的新增订单数量
SQL: SELECT DATE(created_at) AS 日期, COUNT(*) AS 订单数
     FROM orders
     WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
     GROUP BY DATE(created_at)
     ORDER BY 日期 ASC

用户: 找出消费金额最高的前10位用户
SQL: SELECT u.name AS 用户名, u.email, SUM(o.total_amount) AS 总消费
     FROM users u
     JOIN orders o ON o.user_id = u.id
     GROUP BY u.id, u.name, u.email
     ORDER BY 总消费 DESC
     LIMIT 10
"""

# ── 图表生成指令 ──────────────────────────────────────────────────────────────

CHART_GENERATION_PROMPT = """根据以下 SQL 查询结果，生成合适的 ECharts 图表配置。

查询问题: {question}
SQL 语句: {sql}
查询结果（前10行）:
{result_preview}

## 图表选择规则
- 时间序列/趋势数据 → 折线图 (line)
- 分类对比/排名 → 柱状图 (bar)
- 占比/构成分析 → 饼图 (pie)
- 多维度数据/无明显规律 → 柱状图 (bar)

## 要求
- 图表标题要简洁描述数据含义（中文）
- 坐标轴标签使用中文
- 数据格式化（如金额保留2位小数，百分比显示%）
- 颜色方案使用 ECharts 默认主题

调用 generate_chart 工具，传入 chart_type 和 echarts_option。
"""

# ── 错误修复提示 ──────────────────────────────────────────────────────────────

SQL_FIX_PROMPT = """你之前生成的 SQL 执行时遇到了错误，请修正。

原始问题: {question}
Schema 上下文:
{schema_context}

错误的 SQL:
{bad_sql}

错误信息:
{error_message}

## 修正要求
1. 仔细检查表名、字段名是否与 Schema 一致（区分大小写）
2. 检查 JOIN 条件是否正确
3. 确保字段聚合方式（GROUP BY）与 SELECT 中的非聚合字段一致
4. 修正后直接调用 execute_sql 工具重新执行
"""


def build_system_prompt(schema_context: str, chat_history: str) -> str:
    """构建包含 Schema 上下文和对话历史的 System Prompt。"""
    return SYSTEM_PROMPT.format(
        schema_context=schema_context or "（暂无相关表结构，请检查数据源配置）",
        chat_history=chat_history or "（无历史对话）",
    )


def build_fix_prompt(
    question: str,
    schema_context: str,
    bad_sql: str,
    error_message: str,
) -> str:
    """构建 SQL 修复 Prompt。"""
    return SQL_FIX_PROMPT.format(
        question=question,
        schema_context=schema_context,
        bad_sql=bad_sql,
        error_message=error_message,
    )
