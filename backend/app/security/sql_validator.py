"""SQL 安全校验 — 仅允许 SELECT 语句，防止 SQL 注入和危险操作。

校验规则：
1. 只允许单条 SELECT 语句（禁止 INSERT/UPDATE/DELETE/DROP/CREATE 等）
2. 禁止危险关键字（DROP/TRUNCATE/ALTER/EXEC/EXECUTE/xp_）
3. 禁止注释注入（--、/**/）
4. 禁止多语句（分号分隔）
5. 语法解析通过（sqlparse）
"""
import logging
import re

import sqlparse
from sqlparse.sql import Statement
from sqlparse.tokens import Keyword, DML

logger = logging.getLogger(__name__)

# 危险关键字黑名单（大写）
_DANGEROUS_KEYWORDS = frozenset({
    "INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER",
    "TRUNCATE", "EXEC", "EXECUTE", "GRANT", "REVOKE",
    "LOAD", "OUTFILE", "DUMPFILE", "INTO",
})

# 危险模式（正则）
_DANGEROUS_PATTERNS = [
    re.compile(r"--"),                       # 行注释
    re.compile(r"/\*.*?\*/", re.DOTALL),     # 块注释
    re.compile(r"\bxp_\w+", re.IGNORECASE), # SQL Server 扩展存储过程
    re.compile(r";\s*\w", re.IGNORECASE),   # 多语句（分号后跟词）
]


class SQLValidationError(Exception):
    """SQL 校验失败异常。"""
    pass


def validate_sql(sql: str) -> str:
    """校验 SQL 语句安全性，返回清理后的 SQL。

    Args:
        sql: 待校验的 SQL 字符串

    Returns:
        清理后（strip）的 SQL 字符串

    Raises:
        SQLValidationError: 校验失败，包含具体原因
    """
    if not sql or not sql.strip():
        raise SQLValidationError("SQL 语句不能为空")

    sql = sql.strip().rstrip(";")

    # 1. 危险模式检测
    for pattern in _DANGEROUS_PATTERNS:
        if pattern.search(sql):
            raise SQLValidationError(f"SQL 包含危险模式: {pattern.pattern}")

    # 2. sqlparse 解析
    statements = sqlparse.parse(sql)
    if not statements or len(statements) == 0:
        raise SQLValidationError("无法解析 SQL 语句")

    if len(statements) > 1:
        raise SQLValidationError("不允许多条 SQL 语句（只允许单条 SELECT）")

    stmt: Statement = statements[0]

    # 3. 必须是 SELECT 语句
    stmt_type = stmt.get_type()
    if stmt_type != "SELECT":
        raise SQLValidationError(
            f"只允许 SELECT 查询，不允许 {stmt_type or '未知类型'} 语句"
        )

    # 4. Token 级别危险关键字检测
    for token in stmt.flatten():
        token_upper = token.normalized.upper()
        if token.ttype in (Keyword, DML) and token_upper in _DANGEROUS_KEYWORDS:
            raise SQLValidationError(f"SQL 包含禁止的关键字: {token_upper}")

    logger.debug("SQL 校验通过: %s", sql[:100])
    return sql


def is_safe_sql(sql: str) -> tuple[bool, str]:
    """校验 SQL 安全性，返回 (is_safe, message)，不抛异常。"""
    try:
        validate_sql(sql)
        return True, "SQL 校验通过"
    except SQLValidationError as e:
        return False, str(e)
