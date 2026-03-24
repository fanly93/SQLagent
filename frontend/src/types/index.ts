/**
 * 全局 TypeScript 类型定义
 *
 * 字段命名规范：
 *   - 严格对齐后端 Python 模型的 snake_case 字段名（FastAPI 默认不做转换）
 *   - 前端直接使用 `datasource.database_name`、`message.sql_query` 等原始字段
 *   - 日期字段后端返回 ISO 8601 字符串（如 "2026-03-23T16:12:45"）
 */

// ─────────────────────────────────────────────────────────────────────────────
// 数据源（对应后端 DatasourceOut）
// ─────────────────────────────────────────────────────────────────────────────

export type DatasourceStatus = 'connected' | 'disconnected' | 'error'

export interface Datasource {
  id: string
  name: string
  host: string
  port: number
  username: string
  database_name: string      // 数据库名（snake_case，与后端一致）
  description: string | null
  is_active: boolean         // 是否为当前全局活跃数据源
  is_demo: boolean           // 内置演示库（不可删除）
  status: DatasourceStatus
  schema_synced_at: string | null  // ISO datetime，最后 Schema 同步时间
  created_at: string
  updated_at: string
}

/** POST /api/datasources 请求体（对应后端 DatasourceCreate）*/
export interface DatasourceCreateParams {
  name: string
  host: string
  port: number
  username: string
  password: string           // 明文密码，后端加密存储
  database_name: string
  description?: string
}

/** PUT /api/datasources/{id} 请求体（对应后端 DatasourceUpdate）*/
export type DatasourceUpdateParams = Partial<DatasourceCreateParams>

/** POST /api/datasources/{id}/test 返回体 */
export interface TestConnectionResult {
  success: boolean
  message: string
}

/** POST /api/datasources/{id}/sync-schema 返回体 */
export interface SyncSchemaResult {
  message: string
  datasource_id: string
}

// ─────────────────────────────────────────────────────────────────────────────
// 会话（对应后端 ConversationOut）
// ─────────────────────────────────────────────────────────────────────────────

export interface Conversation {
  id: string
  title: string
  datasource_id: string | null  // 创建会话时的活跃数据源（快照）
  created_at: string
  updated_at: string
}

/** POST /api/conversations 请求体（对应后端 ConversationCreate）*/
export interface ConversationCreateParams {
  title?: string   // 默认 "新对话"
}

/** PUT /api/conversations/{id} 请求体（对应后端 ConversationUpdate）*/
export interface ConversationUpdateParams {
  title: string
}

// ─────────────────────────────────────────────────────────────────────────────
// 消息（对应后端 MessageOut）
// ─────────────────────────────────────────────────────────────────────────────

export type MessageRole = 'user' | 'assistant'

export interface Message {
  id: string
  conversation_id: string
  role: MessageRole
  content: string
  sql_query: string | null        // 生成的 SQL 语句
  query_result: QueryData | null  // SQL 执行结果
  chart_config: ChartData | null  // ECharts 配置
  datasource_id: string | null    // 执行时的数据源 ID
  token_usage: number | null
  created_at: string
}

// ─────────────────────────────────────────────────────────────────────────────
// 聊天请求（对应后端 ChatRequest）
// ─────────────────────────────────────────────────────────────────────────────

export type LLMProvider = 'deepseek' | 'qwen' | 'openai'

export interface ChatRequest {
  conversation_id: string
  question: string
  llm_provider?: LLMProvider   // 不传则后端使用 DEFAULT_LLM_PROVIDER
}

// ─────────────────────────────────────────────────────────────────────────────
// SSE 事件类型（后端 /api/chat 流式返回）
// ─────────────────────────────────────────────────────────────────────────────

export type SSEEventType = 'thinking' | 'sql' | 'data' | 'chart' | 'text' | 'error' | 'done'

export interface SSEEvent<T = unknown> {
  type: SSEEventType
  data: T
}

/** thinking 事件数据：Agent 思考步骤提示 */
export interface ThinkingData {
  step: string    // 如 "load_context" / "sql_generation" / "executing_sql"
  message: string // 如 "正在生成 SQL 查询..."
}

/** sql 事件数据：生成的 SQL 语句 */
export interface SQLData {
  sql: string
}

/** data 事件数据：SQL 查询结果（对应后端 execute_sql_node 推送） */
export interface QueryData {
  columns: string[]
  rows: (string | number | null)[][]
}

/** chart 事件数据：ECharts 图表配置（对应后端 generate_chart 工具调用结果） */
export interface ChartData {
  type: 'bar' | 'line' | 'pie'
  option: Record<string, unknown>  // 完整的 ECharts option 对象
}

/** text 事件数据：文字解读内容 */
export interface TextData {
  content: string
  delta?: boolean  // true 表示流式追加（预留，当前为完整内容）
}

/** error 事件数据：错误信息 */
export interface ErrorData {
  message: string
  code?: string  // 如 "NO_ACTIVE_DATASOURCE" / "AGENT_ERROR" / "MAX_RETRY_EXCEEDED"
}

/** done 事件数据：流式结束标记 */
export interface DoneData {
  total_tokens?: number
}

// ─────────────────────────────────────────────────────────────────────────────
// 前端内部使用的 UI 消息类型（扩展 Message，加入流式中间状态）
// ─────────────────────────────────────────────────────────────────────────────

/** 前端气泡展示的消息（含流式状态） */
export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  sql_query?: string | null
  query_result?: QueryData | null
  chart_config?: ChartData | null
  thinking?: ThinkingData[]   // 当前思考步骤列表（流式过程中追加）
  isStreaming?: boolean        // true = 正在流式输出
  token_usage?: number | null
  created_at: string
}
