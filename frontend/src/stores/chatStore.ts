/**
 * 聊天/消息全局状态 (Zustand)
 */
import { create } from 'zustand'
import type {
  ChatMessage,
  Message,
  QueryData,
  ChartData,
  ThinkingData,
} from '../types'
import { streamChat, type SSECallbacks } from '../services/chatApi'
import * as convApi from '../services/conversationApi'
import { useConversationStore } from './conversationStore'
import type { LLMProvider } from '../types'

interface ChatState {
  messages: ChatMessage[]
  isStreaming: boolean
  abortController: AbortController | null
  currentChart: ChartData | null
  currentQueryData: QueryData | null
  historyLoading: boolean
  error: string | null
  /** 当前选择的 LLM 供应商（null = 后端默认值） */
  llmProvider: LLMProvider | null

  loadHistory: (conversationId: string) => Promise<void>
  sendMessage: (conversationId: string, question: string) => void
  stopStreaming: () => void
  clearMessages: () => void
  clearError: () => void
  setLLMProvider: (provider: LLMProvider | null) => void
}

function toUIMessage(msg: Message): ChatMessage {
  return {
    id: msg.id,
    role: msg.role,
    content: msg.content,
    sql_query: msg.sql_query,
    query_result: msg.query_result as QueryData | null,
    chart_config: msg.chart_config as ChartData | null,
    token_usage: msg.token_usage,
    created_at: msg.created_at,
    isStreaming: false,
  }
}

const tmpId = () => `tmp-${Date.now()}-${Math.random().toString(36).slice(2)}`

export const useChatStore = create<ChatState>((set, get) => ({
  messages: [],
  isStreaming: false,
  abortController: null,
  currentChart: null,
  currentQueryData: null,
  historyLoading: false,
  error: null,
  llmProvider: null,

  loadHistory: async (conversationId) => {
    set({ historyLoading: true, error: null, messages: [] })
    try {
      const history = await convApi.getMessages(conversationId)
      const messages = history.map(toUIMessage)
      const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant')
      set({
        messages,
        historyLoading: false,
        currentChart: lastAssistant?.chart_config ?? null,
        currentQueryData: lastAssistant?.query_result ?? null,
      })
    } catch (e) {
      set({ error: String(e), historyLoading: false })
    }
  },

  sendMessage: (conversationId, question) => {
    get().stopStreaming()

    const userMsgId = tmpId()
    const assistantMsgId = tmpId()
    const now = new Date().toISOString()

    // ★ Fix1：新查询开始时清空上一次的图表和数据，避免右侧面板显示过期结果
    set((state) => ({
      isStreaming: true,
      error: null,
      currentChart: null,
      currentQueryData: null,
      messages: [
        ...state.messages,
        {
          id: userMsgId,
          role: 'user',
          content: question,
          created_at: now,
          isStreaming: false,
        },
        {
          id: assistantMsgId,
          role: 'assistant',
          content: '',
          created_at: now,
          isStreaming: true,
          thinking: [],
        },
      ],
    }))

    const patchAssistant = (patch: Partial<ChatMessage>) => {
      set((state) => ({
        messages: state.messages.map((m) =>
          m.id === assistantMsgId ? { ...m, ...patch } : m,
        ),
      }))
    }

    const callbacks: SSECallbacks = {
      onThinking: (data: ThinkingData) => {
        set((state) => ({
          messages: state.messages.map((m) =>
            m.id === assistantMsgId
              ? { ...m, thinking: [...(m.thinking ?? []), data] }
              : m,
          ),
        }))
      },

      onSQL: (data) => {
        patchAssistant({ sql_query: data.sql })
      },

      onData: (data: QueryData) => {
        patchAssistant({ query_result: data })
        set({ currentQueryData: data })
      },

      onChart: (data: ChartData) => {
        patchAssistant({ chart_config: data })
        set({ currentChart: data })
      },

      onText: (data) => {
        patchAssistant({ content: data.content })
      },

      onError: (data) => {
        patchAssistant({
          content: `❌ ${data.message}`,
          isStreaming: false,
        })
        set({ isStreaming: false, error: data.message })
      },

      onDone: (data) => {
        patchAssistant({
          isStreaming: false,
          token_usage: data.total_tokens ?? null,
        })
        set({ isStreaming: false, abortController: null })

        // ★ Fix3：done 事件后同步更新会话标题（取问题前 15 字）
        const convStore = useConversationStore.getState()
        const activeId = convStore.activeConversationId
        const activeConv = convStore.conversations.find((c) => c.id === activeId)
        // 只在标题仍为默认值时更新，避免覆盖用户手动重命名
        if (activeId && activeConv && activeConv.title === '新对话') {
          const newTitle = question.slice(0, 15) || '新对话'
          // 先乐观更新本地显示
          convStore.patchConversation(activeId, { title: newTitle })
          // 再异步持久化到后端
          convStore.renameConversation(activeId, newTitle).catch(() => {
            // 持久化失败则回滚（不影响体验）
            convStore.patchConversation(activeId, { title: activeConv.title })
          })
        }
      },

      onNetworkError: (error) => {
        patchAssistant({
          content: `❌ 网络错误：${error.message}`,
          isStreaming: false,
        })
        set({ isStreaming: false, error: error.message, abortController: null })
      },
    }

    const { llmProvider } = get()
    const ctrl = streamChat(conversationId, question, callbacks, llmProvider ?? undefined)
    set({ abortController: ctrl })
  },

  stopStreaming: () => {
    const { abortController } = get()
    if (abortController) {
      abortController.abort()
    }
    set((state) => ({
      isStreaming: false,
      abortController: null,
      messages: state.messages.map((m) =>
        m.isStreaming ? { ...m, isStreaming: false } : m,
      ),
    }))
  },

  clearMessages: () => {
    get().stopStreaming()
    set({ messages: [], currentChart: null, currentQueryData: null, error: null })
  },

  clearError: () => set({ error: null }),

  setLLMProvider: (provider) => set({ llmProvider: provider }),
}))
