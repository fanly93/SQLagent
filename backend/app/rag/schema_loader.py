"""Schema 元数据提取 — 从目标 MySQL 数据库提取表结构文本，用于 FAISS 向量化。

使用 LangChain Community 的 SQLDatabase（同步驱动 pymysql），
通过 asyncio.to_thread 在 FastAPI 异步上下文中调用。

返回格式：每张表对应一段文本（DDL + 3行样例数据），直接传入 FAISS.from_texts()。
"""
import asyncio
import logging

from langchain_community.utilities import SQLDatabase

logger = logging.getLogger(__name__)


def _sync_extract(
    host: str,
    port: int,
    username: str,
    plain_password: str,
    database_name: str,
) -> list[dict]:
    """同步函数：提取所有表的 Schema 文本和元数据。

    Returns:
        list of {"text": str, "metadata": {"table": str, "datasource": str}}
    """
    uri = (
        f"mysql+pymysql://{username}:{plain_password}"
        f"@{host}:{port}/{database_name}?charset=utf8mb4"
    )
    db = SQLDatabase.from_uri(
        uri,
        sample_rows_in_table_info=3,
        include_tables=None,
    )
    table_names = db.get_usable_table_names()
    logger.info("Schema 提取 — 发现 %d 张表: %s", len(table_names), table_names)

    results = []
    for table in table_names:
        try:
            schema_text = db.get_table_info([table])
            results.append({
                "text": schema_text,
                "metadata": {
                    "table": table,
                    "database": database_name,
                    "host": host,
                },
            })
        except Exception as e:
            logger.warning("表 %s 提取 Schema 失败: %s", table, e)

    return results


async def extract_schema_texts(
    host: str,
    port: int,
    username: str,
    plain_password: str,
    database_name: str,
) -> list[dict]:
    """异步封装：在线程池中运行同步 Schema 提取。

    Returns:
        list of {"text": str, "metadata": dict}
    """
    return await asyncio.to_thread(
        _sync_extract, host, port, username, plain_password, database_name
    )


def get_all_table_names(
    host: str,
    port: int,
    username: str,
    plain_password: str,
    database_name: str,
) -> list[str]:
    """同步获取所有表名（在线程池中调用）。"""
    uri = (
        f"mysql+pymysql://{username}:{plain_password}"
        f"@{host}:{port}/{database_name}?charset=utf8mb4"
    )
    db = SQLDatabase.from_uri(uri)
    return db.get_usable_table_names()


def get_table_schema(
    host: str,
    port: int,
    username: str,
    plain_password: str,
    database_name: str,
    table_names: list[str] | None = None,
) -> str:
    """同步获取指定表（或全部表）的 Schema 文本（DDL + 样例行）。"""
    uri = (
        f"mysql+pymysql://{username}:{plain_password}"
        f"@{host}:{port}/{database_name}?charset=utf8mb4"
    )
    db = SQLDatabase.from_uri(uri, sample_rows_in_table_info=3)
    return db.get_table_info(table_names)
