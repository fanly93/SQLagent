import { useEffect, useRef } from 'react'
import { Spin } from 'antd'
import MessageBubble from './MessageBubble'
import { useChatStore } from '../../stores/chatStore'

interface Props {
  /** 空状态时展示的内容 */
  emptySlot?: React.ReactNode
}

export default function MessageList({ emptySlot }: Props) {
  const { messages, historyLoading } = useChatStore()
  const bottomRef = useRef<HTMLDivElement>(null)

  // 每次消息更新都滚动到底部
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  if (historyLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <Spin description="加载历史消息..." />
      </div>
    )
  }

  if (messages.length === 0) {
    return (
      <div className="flex-1 flex items-center justify-center">
        {emptySlot ?? (
          <div className="text-center text-gray-400">
            <div className="text-4xl mb-3">💬</div>
            <div className="text-base font-medium mb-1">智能问数系统</div>
            <div className="text-sm">输入自然语言，AI 帮你查询数据库并生成可视化图表</div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="flex-1 overflow-y-auto px-6 py-4">
      {messages.map((msg) => (
        <MessageBubble key={msg.id} msg={msg} />
      ))}
      <div ref={bottomRef} />
    </div>
  )
}
