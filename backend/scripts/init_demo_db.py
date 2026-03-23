"""初始化演示数据库 — 创建电商场景演示库并注册为默认数据源。
# -*- coding: utf-8 -*-

使用方法（在 backend/ 目录下运行）：
    python scripts/init_demo_db.py

功能：
1. 在系统 MySQL 中创建数据库 demo_ecommerce（若已存在则跳过）
2. 创建 5 张演示表（users/categories/products/orders/order_items）
3. 填充约 1000 条模拟数据
4. 将演示库注册到 sys_datasources 表（is_demo=True，is_active=True）
5. 触发 Schema 提取 + FAISS 索引构建
"""
import asyncio
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Windows 终端 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 确保可以 import app 模块
sys.path.insert(0, str(Path(__file__).parent.parent))

import pymysql
import pymysql.cursors

from app.core.config import settings

# ── 演示库配置 ────────────────────────────────────────────────────────────────

DEMO_DB_NAME = "demo_ecommerce"
DEMO_DS_NAME = "演示电商数据库"

# ── DDL ──────────────────────────────────────────────────────────────────────

CREATE_TABLES_SQL = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id          INT AUTO_INCREMENT PRIMARY KEY COMMENT '用户ID',
        name        VARCHAR(50)  NOT NULL COMMENT '用户姓名',
        email       VARCHAR(100) NOT NULL UNIQUE COMMENT '电子邮箱',
        gender      ENUM('male','female') DEFAULT 'male' COMMENT '性别',
        age         INT COMMENT '年龄',
        city        VARCHAR(50) COMMENT '所在城市',
        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间'
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';
    """,
    """
    CREATE TABLE IF NOT EXISTS categories (
        id          INT AUTO_INCREMENT PRIMARY KEY COMMENT '分类ID',
        name        VARCHAR(50) NOT NULL COMMENT '分类名称',
        parent_id   INT DEFAULT NULL COMMENT '父分类ID（NULL表示一级分类）',
        FOREIGN KEY (parent_id) REFERENCES categories(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品分类表';
    """,
    """
    CREATE TABLE IF NOT EXISTS products (
        id          INT AUTO_INCREMENT PRIMARY KEY COMMENT '商品ID',
        name        VARCHAR(200) NOT NULL COMMENT '商品名称',
        category_id INT NOT NULL COMMENT '所属分类ID',
        price       DECIMAL(10,2) NOT NULL COMMENT '商品价格（元）',
        stock       INT DEFAULT 0 COMMENT '库存数量',
        created_at  DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '上架时间',
        FOREIGN KEY (category_id) REFERENCES categories(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品表';
    """,
    """
    CREATE TABLE IF NOT EXISTS orders (
        id           INT AUTO_INCREMENT PRIMARY KEY COMMENT '订单ID',
        user_id      INT NOT NULL COMMENT '下单用户ID',
        total_amount DECIMAL(10,2) NOT NULL COMMENT '订单总金额（元）',
        status       ENUM('pending','paid','shipped','completed','cancelled')
                     DEFAULT 'pending' COMMENT '订单状态',
        created_at   DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '下单时间',
        FOREIGN KEY (user_id) REFERENCES users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单表';
    """,
    """
    CREATE TABLE IF NOT EXISTS order_items (
        id          INT AUTO_INCREMENT PRIMARY KEY COMMENT '明细ID',
        order_id    INT NOT NULL COMMENT '所属订单ID',
        product_id  INT NOT NULL COMMENT '商品ID',
        quantity    INT NOT NULL DEFAULT 1 COMMENT '购买数量',
        unit_price  DECIMAL(10,2) NOT NULL COMMENT '成交单价（元）',
        FOREIGN KEY (order_id)   REFERENCES orders(id)   ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='订单明细表';
    """,
]

# ── 模拟数据 ──────────────────────────────────────────────────────────────────

CITIES = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京", "西安", "重庆"]
CATEGORY_DATA = [
    (1, "电子产品", None),
    (2, "手机", 1),
    (3, "笔记本电脑", 1),
    (4, "平板电脑", 1),
    (5, "服装", None),
    (6, "男装", 5),
    (7, "女装", 5),
    (8, "食品", None),
    (9, "零食", 8),
    (10, "饮品", 8),
]

PRODUCT_TEMPLATES = [
    ("iPhone 15 Pro", 2, 8999.00), ("华为 Mate 60 Pro", 2, 6999.00),
    ("小米 14 Ultra", 2, 5999.00), ("OPPO Find X7", 2, 4999.00),
    ("MacBook Pro 14寸", 3, 14999.00), ("ThinkPad X1 Carbon", 3, 10999.00),
    ("联想小新 Pro 16", 3, 5999.00), ("华硕 ROG 枪神8", 3, 12999.00),
    ("iPad Pro 12.9寸", 4, 8999.00), ("华为 MatePad Pro", 4, 4999.00),
    ("男士商务西装", 6, 899.00), ("男士休闲T恤", 6, 199.00),
    ("男士牛仔裤", 6, 399.00), ("女士连衣裙", 7, 599.00),
    ("女士羽绒服", 7, 1299.00), ("女士小白鞋", 7, 499.00),
    ("薯片大礼包", 9, 49.90), ("坚果混合装", 9, 89.90),
    ("巧克力礼盒", 9, 199.00), ("矿泉水24瓶装", 10, 39.90),
    ("果汁饮料箱装", 10, 69.90), ("咖啡胶囊50粒", 10, 199.00),
]

ORDER_STATUSES = ["pending", "paid", "shipped", "completed", "cancelled"]
STATUS_WEIGHTS = [0.05, 0.10, 0.15, 0.60, 0.10]


def _get_connection(database: str = ""):
    return pymysql.connect(
        host=settings.SYS_MYSQL_HOST,
        port=settings.SYS_MYSQL_PORT,
        user=settings.SYS_MYSQL_USER,
        password=settings.SYS_MYSQL_PASSWORD,
        database=database,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def create_database():
    """创建演示数据库（幂等）。"""
    conn = _get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DEMO_DB_NAME}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
        print(f"✅ 数据库 {DEMO_DB_NAME} 已就绪")
    finally:
        conn.close()


def create_tables():
    """创建所有演示表。"""
    conn = _get_connection(DEMO_DB_NAME)
    try:
        with conn.cursor() as cur:
            for ddl in CREATE_TABLES_SQL:
                cur.execute(ddl)
        conn.commit()
        print("✅ 数据表创建完成")
    finally:
        conn.close()


def insert_demo_data():
    """填充模拟数据（幂等：先清空再插入）。"""
    conn = _get_connection(DEMO_DB_NAME)
    try:
        with conn.cursor() as cur:
            # 清空数据（按外键顺序）
            cur.execute("SET FOREIGN_KEY_CHECKS=0")
            for tbl in ["order_items", "orders", "products", "categories", "users"]:
                cur.execute(f"TRUNCATE TABLE {tbl}")
            cur.execute("SET FOREIGN_KEY_CHECKS=1")

            # 插入分类
            for cat_id, name, parent_id in CATEGORY_DATA:
                cur.execute(
                    "INSERT INTO categories (id, name, parent_id) VALUES (%s, %s, %s)",
                    (cat_id, name, parent_id),
                )

            # 插入商品
            for i, (name, cat_id, price) in enumerate(PRODUCT_TEMPLATES, start=1):
                cur.execute(
                    "INSERT INTO products (name, category_id, price, stock) VALUES (%s, %s, %s, %s)",
                    (name, cat_id, price, random.randint(10, 500)),
                )

            # 插入用户（200 名）
            for i in range(1, 201):
                gender = random.choice(["male", "female"])
                name_prefix = ["张", "李", "王", "赵", "刘", "陈", "杨", "黄", "周", "吴"][i % 10]
                name_suffix = ["伟", "芳", "娜", "秀", "英", "明", "华", "强", "磊", "洋"][i % 10]
                cur.execute(
                    "INSERT INTO users (name, email, gender, age, city, created_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        f"{name_prefix}{name_suffix}{i}",
                        f"user{i}@example.com",
                        gender,
                        random.randint(18, 65),
                        random.choice(CITIES),
                        datetime(2022, 1, 1) + timedelta(days=random.randint(0, 730)),
                    ),
                )

            # 插入订单和订单明细（每用户 3-8 个订单，共约 800-1000 条）
            order_id = 0
            base_date = datetime(2023, 1, 1)
            for user_id in range(1, 201):
                for _ in range(random.randint(3, 8)):
                    order_id += 1
                    order_date = base_date + timedelta(days=random.randint(0, 720))
                    status = random.choices(ORDER_STATUSES, STATUS_WEIGHTS)[0]

                    # 随机选 1-4 件商品
                    n_items = random.randint(1, 4)
                    product_ids = random.sample(range(1, len(PRODUCT_TEMPLATES) + 1), n_items)
                    total = 0.0
                    items = []
                    for pid in product_ids:
                        qty = random.randint(1, 3)
                        price = PRODUCT_TEMPLATES[pid - 1][2]
                        discount = random.uniform(0.85, 1.0)
                        unit_price = round(price * discount, 2)
                        total += unit_price * qty
                        items.append((pid, qty, unit_price))

                    cur.execute(
                        "INSERT INTO orders (id, user_id, total_amount, status, created_at) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (order_id, user_id, round(total, 2), status, order_date),
                    )
                    for pid, qty, unit_price in items:
                        cur.execute(
                            "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                            "VALUES (%s, %s, %s, %s)",
                            (order_id, pid, qty, unit_price),
                        )

        conn.commit()
        print(f"✅ 演示数据填充完成（{order_id} 条订单）")
    finally:
        conn.close()


async def register_demo_datasource():
    """将演示库注册到 sys_datasources（幂等）。"""
    from app.core.database import AsyncSessionLocal, init_db
    from app.models.datasource import Datasource
    from app.services.datasource_service import (
        create_datasource, activate_datasource, sync_schema
    )
    from sqlalchemy import select

    await init_db()

    async with AsyncSessionLocal() as session:
        # 检查是否已存在
        result = await session.execute(
            select(Datasource).where(Datasource.database_name == DEMO_DB_NAME)
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"✅ 演示数据源已存在: id={existing.id}")
            ds = existing
        else:
            ds = await create_datasource(
                session,
                name=DEMO_DS_NAME,
                host=settings.SYS_MYSQL_HOST,
                port=settings.SYS_MYSQL_PORT,
                username=settings.SYS_MYSQL_USER,
                plain_password=settings.SYS_MYSQL_PASSWORD,
                database_name=DEMO_DB_NAME,
                description="内置电商场景演示数据库，包含用户/商品/订单数据",
                is_demo=True,
            )
            print(f"✅ 演示数据源已注册: id={ds.id}")

        # 设为活跃
        await activate_datasource(session, ds.id)
        print(f"✅ 演示数据源已设为活跃")

        # 触发 Schema 同步 + FAISS 索引构建
        print("⏳ 正在构建 FAISS 索引（可能需要几秒）...")
        try:
            await sync_schema(session, ds)
            print("✅ FAISS Schema 索引构建完成")
        except Exception as e:
            print(f"⚠️  FAISS 索引构建失败（可后续手动刷新）: {e}")


async def main():
    print("=" * 50)
    print("智能问数系统 — 演示数据库初始化")
    print("=" * 50)

    print("\n[1/4] 创建演示数据库...")
    create_database()

    print("\n[2/4] 创建数据表...")
    create_tables()

    print("\n[3/4] 填充模拟数据...")
    insert_demo_data()

    print("\n[4/4] 注册数据源 + 构建 FAISS 索引...")
    await register_demo_datasource()

    print("\n" + "=" * 50)
    print("✅ 初始化完成！现在可以启动后端服务并开始智能问数。")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
