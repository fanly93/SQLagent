import { Spin } from 'antd'
import { LoadingOutlined, BarChartOutlined } from '@ant-design/icons'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import ThinkingIndicator from './ThinkingIndicator'
import SQLCodeBlock from './SQLCodeBlock'
import { useTypewriter } from '../../hooks/useTypewriter'
import type { ChatMessage } from '../../types'

interface Props {
  msg: ChatMessage
}

export default function MessageBubble({ msg }: Props) {
  const isUser = msg.role === 'user'

  // 打字机效果：仅对已完成（非流式）的助手消息启用动画
  const animatedContent = useTypewriter(
    msg.content ?? '',
    !isUser && !msg.isStreaming && (msg.content?.length ?? 0) > 0,
  )

  if (isUser) {
    return (
      <div className="flex justify-end mb-4">
        <div
          className="max-w-[75%] px-4 py-2.5 rounded-2xl rounded-tr-sm text-sm text-white leading-6"
          style={{ background: '#1677ff' }}
        >
          {msg.content}
        </div>
      </div>
    )
  }

  // ── Assistant 气泡 ──────────────────────────────────────────────────────

  const hasContent = msg.content && msg.content.trim().length > 0
  const showCursor = msg.isStreaming && hasContent
  // 流式时显示原始内容+光标，完成后显示打字机动画内容
  const displayContent = msg.isStreaming ? (msg.content ?? '') : animatedContent
  const isAnimating = !msg.isStreaming && animatedContent !== msg.content

  return (
    <div className="flex justify-start mb-4">
      <div className="max-w-[85%] w-full">
        {/* 头像标识 */}
        <div className="text-xs text-gray-400 mb-1 ml-1">AI 助手</div>

        <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm">
          {/* 思考步骤 */}
          {(msg.thinking?.length ?? 0) > 0 && (
            <ThinkingIndicator
              steps={msg.thinking ?? []}
              streaming={msg.isStreaming ?? false}
            />
          )}

          {/* 流式等待（无内容时展示 spinner） */}
          {msg.isStreaming && !hasContent && (msg.thinking?.length ?? 0) === 0 && (
            <div className="flex items-center gap-2 text-gray-400 text-sm">
              <Spin indicator={<LoadingOutlined spin />} size="small" />
              <span>正在思考...</span>
            </div>
          )}

          {/* 正文内容（Markdown） */}
          {hasContent && (
            <div className="prose prose-sm max-w-none text-gray-700 leading-6">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {displayContent + (showCursor || isAnimating ? '▍' : '')}
              </ReactMarkdown>
            </div>
          )}

          {/* SQL 代码块 */}
          {msg.sql_query && (
            <SQLCodeBlock sql={msg.sql_query} />
          )}

          {/* 图表/数据已加载提示 */}
          {(msg.chart_config || msg.query_result) && (
            <div className="mt-2 flex items-center gap-1 text-xs text-blue-500">
              <BarChartOutlined />
              <span>
                图表与数据已载入右侧面板
                {msg.query_result
                  ? `（${msg.query_result.rows.length > 0 ? msg.query_result.rows.length : '空'} 行 × ${msg.query_result.columns.length} 列）`
                  : ''}
              </span>
            </div>
          )}

          {/* Token 消耗 */}
          {msg.token_usage != null && !msg.isStreaming && (
            <div className="mt-2 text-xs text-gray-300 text-right">
              Token: {msg.token_usage.toLocaleString()}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
