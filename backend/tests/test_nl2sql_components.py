"""
NL2SQL 组件接口测试脚本
=======================
验证以下组件的实际入参 / 出参格式，供 Phase-2 nodes.py / schema_loader.py 编码参考：

  1. SQLDatabase          — 数据库包装器（from_uri / get_table_info / run 等）
  2. SQLDatabaseToolkit   — 4 个工具的 name / description / args_schema / 实际调用
  3. LLM + sql_db_schema  — LLM bind_tools 调用 schema 工具的完整字段
  4. LLM + sql_db_query   — LLM 生成 SQL 并执行的完整字段
  5. 全流程 NL2SQL        — 用户问题 -> LLM 生成 SQL -> 执行 -> 返回结果

数据库：SQLite 内存库（接口与 MySQL 完全一致，不需要启动 MySQL）
LLM  ：优先 DeepSeek，回退 Qwen（兼容 OpenAI 接口）

运行：
    cd f:/projects/sql_agent
    backend/.venv/Scripts/python backend/tests/test_nl2sql_components.py
"""

import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

# ── Windows UTF-8 输出 ────────────────────────────────────────────────────────
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

# ── 加载 .env ─────────────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

SEP  = "-" * 72
SEP2 = "=" * 72


def section(title: str) -> None:
    print(f"\n{SEP2}\n  {title}\n{SEP2}")


def subsection(title: str) -> None:
    print(f"\n{SEP}\n  {title}\n{SEP}")


def dump_json(obj: Any, label: str = "", indent: int = 2) -> None:
    if label:
        print(f"  [{label}]")
    try:
        print(json.dumps(obj, ensure_ascii=False, indent=indent, default=str))
    except Exception:
        print(repr(obj))


# =============================================================================
# 0. 准备：创建 SQLite 演示数据库（电商场景，与 MySQL demo 库结构一致）
# =============================================================================

DB_PATH = tempfile.mktemp(suffix=".db")


def create_demo_db(db_path: str) -> None:
    """创建带中文 COMMENT 的电商演示库（SQLite 版）"""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT    NOT NULL,   -- 用户姓名
        email      TEXT    UNIQUE,     -- 邮箱
        gender     TEXT,               -- 性别 male/female
        age        INTEGER,            -- 年龄
        city       TEXT,               -- 城市
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE IF NOT EXISTS categories (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        name      TEXT NOT NULL,       -- 分类名称
        parent_id INTEGER              -- 父分类 ID，NULL 表示顶级
    );

    CREATE TABLE IF NOT EXISTS products (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT    NOT NULL,  -- 商品名称
        category_id INTEGER,           -- 所属分类
        price       REAL,              -- 单价（元）
        stock       INTEGER DEFAULT 0, -- 库存数量
        created_at  TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (category_id) REFERENCES categories(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id      INTEGER NOT NULL,  -- 下单用户
        total_amount REAL,              -- 订单总金额（元）
        status       TEXT DEFAULT 'paid', -- 订单状态 pending/paid/shipped/done
        created_at   TEXT DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id   INTEGER NOT NULL,   -- 关联订单
        product_id INTEGER NOT NULL,   -- 关联商品
        quantity   INTEGER DEFAULT 1,  -- 购买数量
        unit_price REAL,               -- 下单时单价
        FOREIGN KEY (order_id)   REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """)

    # 填充样例数据
    cur.executescript("""
    INSERT OR IGNORE INTO categories(id,name,parent_id) VALUES
      (1,'电子产品',NULL),(2,'服装',NULL),(3,'手机',1),(4,'笔记本',1);

    INSERT OR IGNORE INTO users(id,name,email,gender,age,city) VALUES
      (1,'张三','zs@example.com','male',28,'北京'),
      (2,'李四','ls@example.com','female',32,'上海'),
      (3,'王五','ww@example.com','male',25,'广州');

    INSERT OR IGNORE INTO products(id,name,category_id,price,stock) VALUES
      (1,'iPhone 16',3,6999.0,100),
      (2,'MacBook Pro',4,14999.0,50),
      (3,'T恤',2,99.0,500);

    INSERT OR IGNORE INTO orders(id,user_id,total_amount,status,created_at) VALUES
      (1,1,6999.0,'paid','2024-01-15 10:00:00'),
      (2,2,15098.0,'shipped','2024-02-20 14:30:00'),
      (3,1,99.0,'done','2024-03-05 09:15:00');

    INSERT OR IGNORE INTO order_items(id,order_id,product_id,quantity,unit_price) VALUES
      (1,1,1,1,6999.0),
      (2,2,2,1,14999.0),(3,2,3,1,99.0),
      (4,3,3,1,99.0);
    """)

    conn.commit()
    conn.close()
    print(f"  演示数据库已创建: {db_path}")


# =============================================================================
# 1. SQLDatabase 包装器
# =============================================================================

def test_sql_database() -> "SQLDatabase":
    section("1. SQLDatabase 包装器  (langchain_community.utilities)")

    from langchain_community.utilities import SQLDatabase

    create_demo_db(DB_PATH)
    db = SQLDatabase.from_uri(
        f"sqlite:///{DB_PATH}",
        sample_rows_in_table_info=3,  # DDL + 3 行样例
    )

    # 1-A 基础属性
    subsection("1-A  基础属性")
    print(f"  type(db)        : {type(db).__name__}")
    print(f"  db.dialect      : {db.dialect!r}")
    print(f"  db._engine      : {db._engine}")

    # 1-B get_usable_table_names()
    subsection("1-B  get_usable_table_names()")
    tables = db.get_usable_table_names()
    print(f"  return type     : {type(tables).__name__}")
    print(f"  tables          : {tables}")

    # 1-C get_table_info() — 全部表
    subsection("1-C  get_table_info(table_names=None)  — 全部表")
    info_all = db.get_table_info()
    print(f"  return type     : {type(info_all).__name__}")
    print(f"  length (chars)  : {len(info_all)}")
    print(f"  内容预览 (前 600 字符):\n{info_all[:600]}")

    # 1-D get_table_info() — 指定表
    subsection("1-D  get_table_info(['orders','users'])  — 指定表")
    info_partial = db.get_table_info(["orders", "users"])
    print(f"  return type     : {type(info_partial).__name__}")
    print(f"  length (chars)  : {len(info_partial)}")
    print(f"  内容:\n{info_partial}")

    # 1-E run() — 执行 SQL
    subsection("1-E  run(sql)  — 执行查询")
    sql1 = "SELECT id, user_id, total_amount, status FROM orders LIMIT 3"
    result = db.run(sql1)
    print(f"  SQL             : {sql1}")
    print(f"  return type     : {type(result).__name__}")
    print(f"  result          : {result!r}")

    sql2 = "SELECT category_id, COUNT(*) AS cnt, SUM(price) AS total FROM products GROUP BY category_id"
    result2 = db.run(sql2)
    print(f"\n  SQL             : {sql2}")
    print(f"  return type     : {type(result2).__name__}")
    print(f"  result          : {result2!r}")

    # 1-F run() 出错时的返回
    subsection("1-F  run(sql) — SQL 出错时的返回值")
    bad_sql = "SELECT * FROM non_existent_table LIMIT 1"
    try:
        err_result = db.run(bad_sql)
        print(f"  error result    : {err_result!r}")
        print(f"  return type     : {type(err_result).__name__}")
    except Exception as e:
        print(f"  抛出异常: {type(e).__name__}: {e}")

    return db


# =============================================================================
# 2. SQLDatabaseToolkit — 4 个工具的 schema 和实际调用
# =============================================================================

def test_sql_toolkit(db, llm) -> dict:
    section("2. SQLDatabaseToolkit — 4 个工具")

    from langchain_community.agent_toolkits import SQLDatabaseToolkit

    toolkit = SQLDatabaseToolkit(db=db, llm=llm)
    tools = toolkit.get_tools()
    tools_map = {t.name: t for t in tools}

    subsection("2-0  工具列表总览")
    print(f"  工具数量: {len(tools)}")
    for t in tools:
        print(f"  - {t.name:<30}  {type(t).__name__}")

    # ── 2-A  sql_db_list_tables ──────────────────────────────────────────────
    subsection("2-A  sql_db_list_tables")
    tool_list = tools_map["sql_db_list_tables"]
    print(f"  name            : {tool_list.name!r}")
    print(f"  description     : {tool_list.description}")
    print(f"  args_schema     : {tool_list.args_schema}")

    # 直接 invoke（空字符串参数）
    result_list = tool_list.invoke("")
    print(f"\n  invoke('')")
    print(f"  return type     : {type(result_list).__name__}")
    print(f"  result          : {result_list!r}")

    # 模拟 LLM tool_call 方式调用
    tool_call = {"name": "sql_db_list_tables", "args": {}, "id": "call_001", "type": "tool_call"}
    result_tc = tool_list.invoke(tool_call)
    print(f"\n  invoke(tool_call_dict)")
    print(f"  tool_call       : {tool_call}")
    print(f"  return type     : {type(result_tc).__name__}")
    print(f"  result content  : {result_tc.content!r}")
    print(f"  tool_call_id    : {result_tc.tool_call_id!r}")

    # ── 2-B  sql_db_schema ───────────────────────────────────────────────────
    subsection("2-B  sql_db_schema")
    tool_schema = tools_map["sql_db_schema"]
    print(f"  name            : {tool_schema.name!r}")
    print(f"  description     : {tool_schema.description}")
    if tool_schema.args_schema:
        print(f"  args_schema fields: {list(tool_schema.args_schema.model_fields.keys())}")

    # 单表
    result_schema1 = tool_schema.invoke("orders")
    print(f"\n  invoke('orders')")
    print(f"  return type     : {type(result_schema1).__name__}")
    print(f"  result (前 400 字符):\n{str(result_schema1)[:400]}")

    # 多表（逗号分隔）
    result_schema2 = tool_schema.invoke("orders, users")
    print(f"\n  invoke('orders, users')")
    print(f"  return type     : {type(result_schema2).__name__}")
    print(f"  result (前 500 字符):\n{str(result_schema2)[:500]}")

    # 模拟 LLM tool_call 方式
    tool_call_s = {"name": "sql_db_schema", "args": {"table_names": "orders, products"}, "id": "call_002", "type": "tool_call"}
    result_tc_s = tool_schema.invoke(tool_call_s)
    print(f"\n  invoke(tool_call_dict) args={{'table_names': 'orders, products'}}")
    print(f"  return type(content): {type(result_tc_s.content).__name__}")
    print(f"  content (前 300 字符): {result_tc_s.content[:300]}")
    print(f"  tool_call_id    : {result_tc_s.tool_call_id!r}")

    # ── 2-C  sql_db_query_checker ────────────────────────────────────────────
    subsection("2-C  sql_db_query_checker")
    tool_checker = tools_map["sql_db_query_checker"]
    print(f"  name            : {tool_checker.name!r}")
    print(f"  description     : {tool_checker.description}")
    if tool_checker.args_schema:
        print(f"  args_schema fields: {list(tool_checker.args_schema.model_fields.keys())}")

    # 检查一条正确 SQL
    good_sql = "SELECT u.name, SUM(o.total_amount) FROM orders o JOIN users u ON o.user_id=u.id GROUP BY u.id ORDER BY 2 DESC LIMIT 5"
    result_check_ok = tool_checker.invoke(good_sql)
    print(f"\n  invoke(good_sql)")
    print(f"  input SQL       : {good_sql}")
    print(f"  return type     : {type(result_check_ok).__name__}")
    print(f"  result          : {result_check_ok!r}")

    # 检查一条有潜在问题的 SQL（NULL IN 问题）
    bad_sql_null = "SELECT * FROM orders WHERE status NOT IN (SELECT status FROM orders WHERE total_amount > 10000)"
    result_check_bad = tool_checker.invoke(bad_sql_null)
    print(f"\n  invoke(bad_sql_with_null_risk)")
    print(f"  input SQL       : {bad_sql_null[:80]}...")
    print(f"  return type     : {type(result_check_bad).__name__}")
    print(f"  result          : {result_check_bad!r}")

    # ── 2-D  sql_db_query ────────────────────────────────────────────────────
    subsection("2-D  sql_db_query")
    tool_query = tools_map["sql_db_query"]
    print(f"  name            : {tool_query.name!r}")
    print(f"  description     : {tool_query.description}")
    if tool_query.args_schema:
        print(f"  args_schema fields: {list(tool_query.args_schema.model_fields.keys())}")

    # 正常查询
    sql_ok = "SELECT u.name, COUNT(o.id) AS order_cnt, SUM(o.total_amount) AS total FROM orders o JOIN users u ON o.user_id=u.id GROUP BY u.id"
    result_query_ok = tool_query.invoke(sql_ok)
    print(f"\n  invoke(sql_ok)")
    print(f"  SQL             : {sql_ok}")
    print(f"  return type     : {type(result_query_ok).__name__}")
    print(f"  result          : {result_query_ok!r}")

    # 模拟 LLM tool_call 方式
    tool_call_q = {"name": "sql_db_query", "args": {"query": sql_ok}, "id": "call_003", "type": "tool_call"}
    result_tc_q = tool_query.invoke(tool_call_q)
    print(f"\n  invoke(tool_call_dict)")
    print(f"  return type(content): {type(result_tc_q.content).__name__}")
    print(f"  content         : {result_tc_q.content!r}")
    print(f"  tool_call_id    : {result_tc_q.tool_call_id!r}")

    # SQL 出错时
    bad_sql2 = "SELECT * FROM non_exist_table"
    result_query_err = tool_query.invoke(bad_sql2)
    print(f"\n  invoke(bad_sql)")
    print(f"  SQL             : {bad_sql2}")
    print(f"  return type     : {type(result_query_err).__name__}")
    print(f"  error result    : {result_query_err!r}")

    return tools_map


# =============================================================================
# 3. LLM bind_tools — 实际 tool_calls 字段与 ToolMessage 构建
# =============================================================================

def test_llm_with_sql_tools(db, llm, tools_map: dict) -> None:
    section("3. LLM bind_tools — SQL 工具调用字段")

    from langchain_core.messages import HumanMessage, ToolMessage

    schema_tools = [tools_map["sql_db_schema"], tools_map["sql_db_list_tables"]]

    # ── 3-A  LLM 调用 list_tables ─────────────────────────────────────────────
    subsection("3-A  LLM -> sql_db_list_tables (forced tool_choice)")
    llm_schema = llm.bind_tools(schema_tools, tool_choice="sql_db_list_tables")
    resp = llm_schema.invoke([HumanMessage("当前数据库有哪些表？")])

    print(f"  AIMessage.content      : {resp.content!r}")
    print(f"  AIMessage.tool_calls   :")
    for tc in resp.tool_calls:
        print(f"    name  : {tc['name']!r}")
        print(f"    args  : {tc['args']}")
        print(f"    id    : {tc['id']!r}")
        print(f"    type  : {tc.get('type')!r}")

    # 执行工具并构建 ToolMessage
    result = tools_map["sql_db_list_tables"].invoke(resp.tool_calls[0])
    print(f"\n  ToolMessage:")
    print(f"    type            : {type(result).__name__}")
    print(f"    .content        : {result.content!r}")
    print(f"    .tool_call_id   : {result.tool_call_id!r}")
    print(f"    .name           : {getattr(result, 'name', None)!r}")

    # ── 3-B  LLM 调用 sql_db_schema ───────────────────────────────────────────
    subsection("3-B  LLM -> sql_db_schema (自由选择工具)")
    llm_schema_free = llm.bind_tools(schema_tools)
    messages = [
        HumanMessage("我需要查询用户的订单总金额，请获取 users 和 orders 表的 Schema")
    ]
    resp2 = llm_schema_free.invoke(messages)

    print(f"  AIMessage.content      : {resp2.content!r}")
    print(f"  AIMessage.tool_calls   :")
    for tc in resp2.tool_calls:
        print(f"    name  : {tc['name']!r}")
        print(f"    args  : {tc['args']}")
        print(f"    id    : {tc['id']!r}")

    # 执行工具，构建 ToolMessage 列表
    tool_messages = []
    for tc in resp2.tool_calls:
        tool_name = tc["name"]
        result = tools_map[tool_name].invoke(tc)
        tool_messages.append(result)
        print(f"\n  ToolMessage for '{tool_name}':")
        print(f"    .content (前200字符) : {result.content[:200]!r}")
        print(f"    .tool_call_id        : {result.tool_call_id!r}")

    # ── 3-C  完整 NL2SQL 流程（多轮对话） ────────────────────────────────────
    subsection("3-C  完整 NL2SQL 流程：list_tables -> schema -> generate_sql -> execute")

    query_tool = tools_map["sql_db_query"]
    all_tools = [
        tools_map["sql_db_list_tables"],
        tools_map["sql_db_schema"],
        tools_map["sql_db_query_checker"],
        tools_map["sql_db_query"],
    ]
    llm_all = llm.bind_tools(all_tools)

    system_msg = {
        "role": "system",
        "content": (
            "你是一个 SQL 数据分析助手。根据用户问题，"
            "先列出所有表，再获取相关表的 Schema，然后生成并执行 SQL 查询。"
            "只能执行 SELECT 语句，不得修改数据。"
            "每次只调用一个工具。"
        ),
    }
    user_question = "查询每位用户的订单数量和总消费金额，按总金额降序排列"
    conversation = [system_msg, {"role": "user", "content": user_question}]

    print(f"  用户问题: {user_question!r}")

    step = 0
    max_steps = 8
    while step < max_steps:
        step += 1
        resp_step = llm_all.invoke(conversation)
        print(f"\n  [Step {step}] AIMessage:")
        print(f"    content    : {resp_step.content!r}")
        print(f"    tool_calls : {[{'name': tc['name'], 'args': tc['args']} for tc in resp_step.tool_calls]}")

        if not resp_step.tool_calls:
            print(f"\n  [最终回答] {resp_step.content}")
            break

        conversation.append(resp_step)

        for tc in resp_step.tool_calls:
            tool_result = tools_map[tc["name"]].invoke(tc)
            conversation.append(tool_result)
            print(f"  [Tool '{tc['name']}'] result (前150字符): {tool_result.content[:150]!r}")

    print(f"\n  总步骤数: {step}")


# =============================================================================
# 4. 字段速查表
# =============================================================================

def print_field_reference() -> None:
    section("4. NL2SQL 组件字段速查（Phase-2 编码参考）")
    print("""
SQLDatabase（langchain_community.utilities.SQLDatabase）
----------------------------------------------------------
  初始化:
    db = SQLDatabase.from_uri(
        "mysql+pymysql://user:pass@host:3306/dbname",
        sample_rows_in_table_info=3,   # DDL 中附带 N 行样例数据
        include_tables=["t1","t2"],    # 可选：只包含指定表
        ignore_tables=["sys_*"],       # 可选：忽略指定表
    )

  属性/方法:
    db.dialect                    str       "mysql" / "sqlite" 等
    db.get_usable_table_names()   list[str] 所有可用表名
    db.get_table_info()           str       全部表的 DDL + 样例（供 Prompt 注入）
    db.get_table_info(["t1","t2"]) str      指定表的 DDL + 样例
    db.run("SELECT ...")          str       查询结果字符串，出错时返回错误描述字符串

SQLDatabaseToolkit 4 个工具（langchain_community.agent_toolkits）
-------------------------------------------------------------------
  工具名                  调用参数（args 字段）              返回类型
  sql_db_list_tables      无（空字符串 / 空 dict）           str  逗号分隔的表名
  sql_db_schema           table_names: str 逗号分隔表名     str  DDL + 样例
  sql_db_query_checker    query: str  待检查的 SQL           str  校正后的 SQL
  sql_db_query            query: str  要执行的 SQL           str  结果 / 错误描述

  直接调用（str 参数）:
    tool.invoke("orders, users")     → str
  LLM tool_call 方式调用（dict 参数）:
    tool.invoke({"name":"...", "args":{...}, "id":"...", "type":"tool_call"})
    → ToolMessage
       .content       str   工具执行结果文本
       .tool_call_id  str   对应 AIMessage.tool_calls[i]["id"]
       .name          str   工具名称

LLM bind_tools 后 invoke() 返回 AIMessage:
  .tool_calls = [
      {
          "name":  "sql_db_schema",          # 工具名
          "args":  {"table_names": "orders"}, # 已 JSON 解析的参数字典
          "id":    "call_xxx",               # 调用 ID
          "type":  "tool_call",
      }
  ]

多轮对话消息列表结构（LangGraph State.messages）:
  [
    SystemMessage(content="...系统提示..."),
    HumanMessage(content="用户问题"),
    AIMessage(content="", tool_calls=[{name,args,id}]),   # LLM 请求工具
    ToolMessage(content="工具结果", tool_call_id="..."),   # 工具执行结果
    AIMessage(content="", tool_calls=[...]),               # LLM 请求下一工具
    ToolMessage(...),
    AIMessage(content="最终回答文本"),                      # 无 tool_calls = 完成
  ]

Phase-2 schema_loader.py 中使用 SQLDatabase 的关键注意事项:
  1. MySQL 连接字符串用 pymysql（同步）: mysql+pymysql://user:pass@host:port/db
     后续 Executor 节点用 aiomysql（异步）: mysql+aiomysql://...
  2. get_table_info() 返回的字符串已包含 CREATE TABLE DDL + 样例数据，
     直接作为 FAISS 向量化的文本来源
  3. 每个数据源对应独立 SQLDatabase 实例，不要跨数据源复用
  4. asyncio.to_thread(db.run, sql) 可在异步上下文中执行同步 db.run()
""")


# =============================================================================
# 主入口
# =============================================================================

def get_llm():
    """获取 LLM（优先 DeepSeek，回退 Qwen）"""
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY", "")
    if deepseek_key:
        try:
            from langchain_deepseek import ChatDeepSeek
            llm = ChatDeepSeek(
                model=os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
                api_key=deepseek_key,
                temperature=0,
                max_tokens=1024,
            )
            print("  使用 LLM: DeepSeek (ChatDeepSeek)")
            return llm
        except ImportError:
            pass

    dashscope_key = os.environ.get("DASHSCOPE_API_KEY", "")
    if dashscope_key:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(
            model=os.environ.get("QWEN_MODEL", "qwen3.5-plus"),
            api_key=dashscope_key,
            base_url=os.environ.get("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
            temperature=0,
            max_tokens=1024,
            extra_body={"enable_thinking": False},
        )
        print("  使用 LLM: Qwen (ChatOpenAI + DashScope compat)")
        return llm

    raise RuntimeError("未配置任何 LLM API Key，请检查 backend/.env")


def main() -> None:
    print(f"\n{SEP2}")
    print("  NL2SQL 组件接口测试")
    print(f"{SEP2}")

    print("\n  初始化 LLM...")
    llm = get_llm()

    results: dict[str, str] = {}

    # 1. SQLDatabase
    try:
        db = test_sql_database()
        results["SQLDatabase"] = "PASS"
    except Exception as e:
        import traceback; traceback.print_exc()
        results["SQLDatabase"] = f"FAIL: {e}"
        return

    # 2. SQLDatabaseToolkit
    try:
        tools_map = test_sql_toolkit(db, llm)
        results["SQLDatabaseToolkit"] = "PASS"
    except Exception as e:
        import traceback; traceback.print_exc()
        results["SQLDatabaseToolkit"] = f"FAIL: {e}"
        return

    # 3. LLM + SQL Tools
    try:
        test_llm_with_sql_tools(db, llm, tools_map)
        results["LLM + SQL Tools"] = "PASS"
    except Exception as e:
        import traceback; traceback.print_exc()
        results["LLM + SQL Tools"] = f"FAIL: {e}"

    # 4. 字段速查
    try:
        print_field_reference()
        results["Field Reference"] = "PASS"
    except Exception as e:
        results["Field Reference"] = f"FAIL: {e}"

    # 清理临时文件
    try:
        import os as _os
        _os.unlink(DB_PATH)
    except Exception:
        pass

    section("测试结果汇总")
    for name, status in results.items():
        flag = "[OK]" if status == "PASS" else "[!!]"
        print(f"  {flag}  {name:<25}  {status}")


if __name__ == "__main__":
    main()
