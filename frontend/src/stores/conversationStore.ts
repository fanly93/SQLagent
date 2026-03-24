/**
 * 会话全局状态 (Zustand)
 *
 * 管理会话列表、当前选中会话，以及 CRUD 操作。
 */
import { create } from 'zustand'
import type { Conversation } from '../types'
import * as api from '../services/conversationApi'

interface ConversationState {
  /** 会话列表（按 updated_at 降序，最新在前） */
  conversations: Conversation[]
  /** 当前选中的会话 ID */
  activeConversationId: string | null
  /** 列表加载中 */
  loading: boolean
  /** 最近一次操作的错误信息 */
  error: string | null

  // ── Getters ───────────────────────────────────────────────────────────────

  /** 获取当前选中的会话对象 */
  activeConversation: () => Conversation | null

  // ── Actions ──────────────────────────────────────────────────────────────

  /** 拉取所有会话列表 */
  fetchConversations: () => Promise<void>
  /**
   * 新建会话
   * 后端自动关联当前活跃数据源（datasource_id 由后端填充）
   */
  createConversation: (title?: string) => Promise<Conversation>
  /** 重命名会话（后端 ConversationUpdate body: { title: string }） */
  renameConversation: (id: string, title: string) => Promise<void>
  /** 删除会话（级联删除所有消息） */
  deleteConversation: (id: string) => Promise<void>
  /** 切换当前选中会话 */
  selectConversation: (id: string | null) => void
  /**
   * 更新列表中指定会话的字段（用于后端 SSE 结束后同步 title 变化）
   * 不触发网络请求，仅修改本地状态
   */
  patchConversation: (id: string, patch: Partial<Conversation>) => void
  /** 清空错误 */
  clearError: () => void
}

export const useConversationStore = create<ConversationState>((set, get) => ({
  conversations: [],
  activeConversationId: null,
  loading: false,
  error: null,

  activeConversation: () => {
    const { conversations, activeConversationId } = get()
    return conversations.find((c) => c.id === activeConversationId) ?? null
  },

  fetchConversations: async () => {
    set({ loading: true, error: null })
    try {
      const conversations = await api.listConversations()
      set({ conversations, loading: false })
    } catch (e) {
      set({ error: String(e), loading: false })
    }
  },

  createConversation: async (title) => {
    set({ error: null })
    const conv = await api.createConversation({ title })
    set((state) => ({
      conversations: [conv, ...state.conversations],
      activeConversationId: conv.id,
    }))
    return conv
  },

  renameConversation: async (id, title) => {
    set({ error: null })
    // 后端 PUT body: { title: string }（对应 ConversationUpdate）
    const updated = await api.updateConversation(id, { title })
    set((state) => ({
      conversations: state.conversations.map((c) => (c.id === id ? updated : c)),
    }))
  },

  deleteConversation: async (id) => {
    set({ error: null })
    await api.deleteConversation(id)
    set((state) => {
      const conversations = state.conversations.filter((c) => c.id !== id)
      const activeConversationId =
        state.activeConversationId === id
          ? (conversations[0]?.id ?? null)
          : state.activeConversationId
      return { conversations, activeConversationId }
    })
  },

  selectConversation: (id) => {
    set({ activeConversationId: id })
  },

  patchConversation: (id, patch) => {
    set((state) => ({
      conversations: state.conversations.map((c) =>
        c.id === id ? { ...c, ...patch } : c,
      ),
    }))
  },

  clearError: () => set({ error: null }),
}))
