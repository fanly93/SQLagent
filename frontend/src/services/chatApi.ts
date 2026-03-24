/**
 * 聊天 SSE 流式 API
 *
 * POST /api/chat
 *   请求体：{ conversation_id: string, question: string }
 *   响应：text/event-stream（SSE 格式）
 *
 * SSE 事件格式（后端推送）：
 *   event: thinking
 *   data: {"step":"load_context","message":"正在加载上下文..."}
 *
 *   event: sql
 *   data: {"sql":"SELECT ..."}
 *
 *   event: data
 *   data: {"columns":["col1","col2"],"rows":[[1,"a"],[2,"b"]]}
 *
 *   event: chart
 *   data: {"type":"bar","option":{...ECharts option...}}
 *
 *   event: text
 *   data: {"content":"查询结果显示..."}
 *
 *   event: error
 *   data: {"message":"...","code":"AGENT_ERROR"}
 *
 *   event: done
 *   data: {"total_tokens":3178}
 *
 * 使用 fetch + ReadableStream 解析，而非 EventSource（EventSource 不支持 POST）
 *
 * 请求 URL 与 Axios 共用 `getChatUrl()`（基于 VITE_API_BASE_URL），支持跨域部署。
 */
import { getChatUrl } from '../config/apiBase'
import type {
  SSEEventType,
  ThinkingData,
  SQLData,
  QueryData,
  ChartData,
  TextData,
  ErrorData,
  DoneData,
  LLMProvider,
} from '../types'

// SSE 事件回调映射
export interface SSECallbacks {
  onThinking?: (data: ThinkingData) => void
  onSQL?: (data: SQLData) => void
  onData?: (data: QueryData) => void
  onChart?: (data: ChartData) => void
  onText?: (data: TextData) => void
  onError?: (data: ErrorData) => void
  onDone?: (data: DoneData) => void
  /** 网络/解析异常时触发（非 SSE error 事件） */
  onNetworkError?: (error: Error) => void
}

/**
 * 发起 SSE 聊天请求
 *
 * @param conversationId - 会话 ID（后端 conversation_id 字段）
 * @param question       - 用户自然语言问题（后端 question 字段）
 * @param callbacks      - 各 SSE 事件的回调函数
 * @returns AbortController — 调用 `.abort()` 可中断流式请求
 *
 * @example
 * const ctrl = streamChat('conv-uuid', '查询用户总数', {
 *   onThinking: (d) => console.log(d.message),
 *   onSQL: (d) => console.log(d.sql),
 *   onData: (d) => setTableData(d),
 *   onChart: (d) => setChartOption(d.option),
 *   onText: (d) => appendText(d.content),
 *   onDone: (d) => console.log('tokens:', d.total_tokens),
 * })
 * // 中断：ctrl.abort()
 */
export function streamChat(
  conversationId: string,
  question: string,
  callbacks: SSECallbacks,
  llmProvider?: LLMProvider,
): AbortController {
  const controller = new AbortController()

  // 使用 IIFE async 函数，让 AbortController 能立即返回
  ;(async () => {
    try {
      const response = await fetch(getChatUrl(), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          conversation_id: conversationId,  // 严格对齐后端 ChatRequest 字段名
          question,
          ...(llmProvider ? { llm_provider: llmProvider } : {}),
        }),
        signal: controller.signal,
      })

      if (!response.ok) {
        const errText = await response.text().catch(() => response.statusText)
        callbacks.onNetworkError?.(new Error(`HTTP ${response.status}: ${errText}`))
        callbacks.onDone?.({})
        return
      }

      if (!response.body) {
        callbacks.onNetworkError?.(new Error('响应体为空'))
        callbacks.onDone?.({})
        return
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      // 解析 SSE 行
      const parseSSEChunk = (chunk: string) => {
        // SSE 格式：多行组成一个事件，事件之间用空行分隔
        // event: {type}\n
        // data: {json}\n
        // \n
        const events = chunk.split('\n\n')
        for (const eventBlock of events) {
          if (!eventBlock.trim()) continue

          let eventType: SSEEventType | null = null
          let dataStr = ''

          for (const line of eventBlock.split('\n')) {
            if (line.startsWith('event:')) {
              eventType = line.slice(6).trim() as SSEEventType
            } else if (line.startsWith('data:')) {
              dataStr = line.slice(5).trim()
            }
          }

          if (!eventType || !dataStr) continue

          let parsed: unknown
          try {
            parsed = JSON.parse(dataStr)
          } catch {
            console.warn('[SSE] JSON 解析失败:', dataStr)
            continue
          }

          dispatchSSEEvent(eventType, parsed, callbacks)
        }
      }

      // 持续读取流
      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })

        // 按换行分割，保留末尾不完整的行
        const lastNewline = buffer.lastIndexOf('\n\n')
        if (lastNewline !== -1) {
          const complete = buffer.slice(0, lastNewline + 2)
          buffer = buffer.slice(lastNewline + 2)
          parseSSEChunk(complete)
        }
      }

      // 处理残余 buffer
      if (buffer.trim()) {
        parseSSEChunk(buffer)
      }
    } catch (error) {
      if ((error as Error).name === 'AbortError') {
        // 用户主动中断，不触发错误回调
        return
      }
      callbacks.onNetworkError?.(error instanceof Error ? error : new Error(String(error)))
      callbacks.onDone?.({})
    }
  })()

  return controller
}

/** 根据事件类型分发到对应回调 */
function dispatchSSEEvent(
  type: SSEEventType,
  data: unknown,
  callbacks: SSECallbacks,
) {
  switch (type) {
    case 'thinking':
      callbacks.onThinking?.(data as ThinkingData)
      break
    case 'sql':
      callbacks.onSQL?.(data as SQLData)
      break
    case 'data':
      callbacks.onData?.(data as QueryData)
      break
    case 'chart':
      callbacks.onChart?.(data as ChartData)
      break
    case 'text':
      callbacks.onText?.(data as TextData)
      break
    case 'error':
      callbacks.onError?.(data as ErrorData)
      break
    case 'done':
      callbacks.onDone?.(data as DoneData)
      break
    default:
      console.warn('[SSE] 未知事件类型:', type, data)
  }
}
