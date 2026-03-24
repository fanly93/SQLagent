# 智能问数系统（SQL Agent）

基于大语言模型的 **自然语言转 SQL** 智能数据分析应用：用户用中文提问，系统自动生成安全的 MySQL 查询、执行并返回结果，同时在 Web 端展示 **ECharts 图表** 与 **数据表格**。

---

## 功能概览

| 能力 | 说明 |
|------|------|
| **多模型** | 支持 DeepSeek、阿里云百炼（Qwen，OpenAI 兼容接口）、OpenAI，可在侧栏切换 |
| **多数据源** | 管理多个 MySQL 连接，全局切换活跃库；密码 AES 加密存储 |
| **Text-to-SQL** | LangGraph 编排：上下文加载 → SQL 生成/校验/执行 → 结果解读与图表配置 |
| **RAG** | 按数据源隔离的 FAISS 索引，检索相关表结构辅助生成 SQL |
| **会话与历史** | 会话、消息持久化在系统库；支持多轮追问与历史加载 |
| **意图识别** | 非数据分析类问题（如打招呼）直接文字回答，不强行查库 |
| **前端三栏** | 左侧会话与数据源，中间对话与 SQL 高亮，右侧图表与表格 |

---

## 技术栈

- **后端**：Python 3.11+、FastAPI、SQLAlchemy 2（async + aiomysql）、LangGraph、LangChain、FAISS、DashScope Embedding  
- **前端**：React 19、TypeScript、Vite 8、Ant Design 6、TailwindCSS、ECharts、Zustand  
- **数据库**：MySQL 8（系统库 `sql_agent_sys` + 业务/演示库）

---

## 环境要求

- **Node.js** 18+（推荐 20+）  
- **Python** 3.11+  
- **MySQL** 8.x，且已创建空库 `sql_agent_sys`（或让应用首次连上后由 ORM 建表，需账号有建表权限）  
- 至少配置 **一种** 大模型 API Key（DeepSeek / DashScope / OpenAI）

---

## 快速开始（本地开发）

### 1. 克隆与 MySQL

```bash
git clone https://github.com/fanly93/SQLagent.git
cd SQLagent
```

在 MySQL 中创建系统库（名称需与 `.env` 一致，默认 `sql_agent_sys`）：

```sql
CREATE DATABASE IF NOT EXISTS sql_agent_sys CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 2. 后端配置与启动

```bash
cd backend
cp .env.example .env
# 编辑 .env：填写 SYS_MYSQL_*、至少一种 LLM 的 API Key、DATASOURCE_ENCRYPT_KEY 等
```

生成数据源加密密钥（Fernet，32 字节 Base64）：

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

将输出写入 `.env` 中的 `DATASOURCE_ENCRYPT_KEY=`。

创建虚拟环境并安装依赖：

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
# source .venv/bin/activate

pip install -r requirements.txt
```

> `backend/requirements.txt` 为 **pip freeze 完整锁定**（含传递依赖），可复现与记录时一致的 Python 环境。

启动 API（默认与前端代理一致，使用 **8001** 端口）：

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

- 健康检查：<http://localhost:8001/health>  
- Swagger 文档：<http://localhost:8001/docs>

### 3. 演示数据与 FAISS（可选但推荐）

在 `backend/` 目录下执行（会创建 `demo_ecommerce` 库、造数、注册数据源并构建向量索引；需本机 MySQL 可写）：

```bash
python scripts/init_demo_db.py
```

> Windows 若控制台乱码，脚本已尽量使用 UTF-8 输出；仍有问题可将终端编码设为 UTF-8。

### 4. 前端安装与启动

```bash
cd ../frontend
cp .env.example .env   # 可选；本地开发一般无需修改（默认走 /api 代理）
npm ci                 # 或 npm install；依赖版本以 package.json + package-lock.json 为准（已锁定）
npm run dev
```

浏览器访问：<http://localhost:5173>

开发环境下，未设置 `VITE_API_BASE_URL` 时请求走相对路径 `/api`，由 Vite **代理**到 `http://localhost:8001`，需先启动后端。

---

## 部署说明

当前仓库**未内置** `docker-compose`，可按下列方式自行部署。

### 方案 A：前后端分离 + 反向代理（推荐）

1. **后端**（示例）  
   ```bash
   cd backend
   source .venv/bin/activate   # 或 Windows 激活 .venv
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8001 --workers 2
   ```
   生产环境建议使用 **gunicorn + uvicorn worker** 或进程管理器（systemd、Supervisor）保活。

2. **前端构建**  

   **同域（推荐）**：Nginx 把 `/api` 反代到后端，构建时**不必**设置 `VITE_API_BASE_URL`（仍为默认 `/api`）。

   **跨域**：前端与 API 不同域名时，在**构建前**设置后端根地址（须带 `/api` 前缀，与 FastAPI 路由一致）：

   ```bash
   cd frontend
   echo "VITE_API_BASE_URL=https://api.example.com/api" > .env.production
   npm ci
   npm run build
   ```

   配置说明见 `frontend/.env.example`；Axios 与 SSE（`chatApi`）均通过 `src/config/apiBase.ts` 读取该变量，行为一致。后端需允许浏览器来源的 CORS（本项目 `CORSMiddleware` 已配置 `allow_origins=["*"]`，生产可按需收紧）。

   产物在 `frontend/dist/`。

3. **Nginx（同域示例）**  
   - `root` 指向 `frontend/dist`  
   - `location /api/` **反向代理**到 `http://127.0.0.1:8001/api/`（保留路径前缀）

4. **环境变量**  
   生产环境在服务器上维护 `backend/.env`（勿提交仓库），确保 `SYS_MYSQL_*`、各厂商 Key、`DATASOURCE_ENCRYPT_KEY` 与线上一致。

### 方案 B：仅内网演示

同一台机器上：后端 `8001` + `npm run dev` 或 `npm run build` + 静态服务器，只要保证浏览器访问的前端能把 `/api` 转到 `8001` 即可。

---

## 目录结构（简要）

```
sql_agent/
├── backend/                 # FastAPI 应用
│   ├── app/
│   │   ├── agents/          # LangGraph 节点与图
│   │   ├── api/             # REST + SSE
│   │   ├── core/            # 配置、数据库、LLM、连接池、加密
│   │   ├── models/          # ORM
│   │   ├── rag/             # Schema + FAISS
│   │   ├── security/        # SQL 校验
│   │   └── services/        # 业务服务
│   ├── scripts/
│   │   └── init_demo_db.py  # 演示库初始化
│   ├── tests/               # 模型与组件测试脚本
│   └── requirements.txt
├── frontend/                # React + Vite
│   └── src/
├── .gitignore
└── README.md
```

---

## 常见问题

| 现象 | 处理 |
|------|------|
| 前端能打开但接口失败 | 确认后端已启动且端口为 **8001**，或与 `vite.config.ts` 中 `proxy.target` 一致 |
| 系统库连接失败 | 检查 `SYS_MYSQL_*`、防火墙、用户权限；后端仍会启动但部分功能不可用 |
| FAISS / Embedding 报错 | 确认 `DASHSCOPE_API_KEY` 与 `EMBEDDING_MODEL`；已安装 `faiss-cpu` |
| 图表空白或切换类型后白屏 | 刷新页面；若持续出现，查看浏览器控制台与后端日志 |

---

## 许可证与贡献

本项目为示例/产品化脚手架，具体许可证以仓库为准。欢迎通过 Issue / PR 反馈问题与改进。
