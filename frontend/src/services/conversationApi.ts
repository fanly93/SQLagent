/**
 * 会话管理 API
 *
 * 接口列表（baseURL = /api）：
 *   GET    /conversations              → Conversation[]        按 updated_at 降序
 *   POST   /conversations              → Conversation          body: ConversationCreateParams
 *   PUT    /conversations/{id}         → Conversation          body: ConversationUpdateParams
 *   DELETE /conversations/{id}         → 204
 *   GET    /conversations/{id}/messages → Message[]            按 created_at 升序
 */
import api from './api'
import type {
  Conversation,
  ConversationCreateParams,
  ConversationUpdateParams,
  Message,
} from '../types'

/** 获取所有会话列表（按最后更新时间降序，最新在前） */
export async function listConversations(): Promise<Conversation[]> {
  const res = await api.get<Conversation[]>('/conversations')
  return res.data
}

/**
 * 创建新会话
 *
 * 后端自动关联当前活跃数据源（datasource_id 由后端填充，无需前端传递）
 * title 默认为 "新对话"，首条消息发送后后端会自动更新为问题前 20 字
 */
export async function createConversation(
  params: ConversationCreateParams = {},
): Promise<Conversation> {
  const body = { title: params.title ?? '新对话' }
  const res = await api.post<Conversation>('/conversations', body)
  return res.data
}

/** 重命名会话（body 必须包含 title 字段，后端 ConversationUpdate 要求非空） */
export async function updateConversation(
  id: string,
  params: ConversationUpdateParams,
): Promise<Conversation> {
  const res = await api.put<Conversation>(`/conversations/${id}`, params)
  return res.data
}

/** 删除会话（级联删除所有消息，后端 CASCADE 设置） */
export async function deleteConversation(id: string): Promise<void> {
  await api.delete(`/conversations/${id}`)
}

/**
 * 获取会话历史消息列表（按 created_at 升序，最早在前）
 *
 * 每条 Message 包含：
 *   role: 'user' | 'assistant'
 *   content: 消息文本
 *   sql_query: 生成的 SQL（可为 null）
 *   query_result: { columns, rows }（可为 null）
 *   chart_config: { type, option }（可为 null）
 *   token_usage: 消耗 token 数（可为 null）
 */
export async function getMessages(conversationId: string): Promise<Message[]> {
  const res = await api.get<Message[]>(`/conversations/${conversationId}/messages`)
  return res.data
}
