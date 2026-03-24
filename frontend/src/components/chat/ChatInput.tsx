import { useState } from 'react'
import { Input, Button, Tooltip } from 'antd'
import { SendOutlined, StopOutlined } from '@ant-design/icons'
import { useChatStore } from '../../stores/chatStore'
import { useConversationStore } from '../../stores/conversationStore'
import { useDatasourceStore } from '../../stores/datasourceStore'

const { TextArea } = Input

export default function ChatInput() {
  const [value, setValue] = useState('')

  const { isStreaming, sendMessage, stopStreaming } = useChatStore()
  const { activeConversationId } = useConversationStore()
  const { activeDatasource } = useDatasourceStore()

  const canSend = value.trim().length > 0 && !!activeConversationId && !isStreaming

  const handleSend = () => {
    if (!canSend) return
    const question = value.trim()
    setValue('')
    sendMessage(activeConversationId!, question)
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      e.preventDefault()
      handleSend()
    }
  }

  const placeholder = !activeDatasource
    ? '请先在左侧选择数据源...'
    : !activeConversationId
      ? '请先新建或选择一个对话...'
      : '输入数据查询问题，Ctrl+Enter 发送'

  return (
    <div className="p-4 bg-white border-t border-gray-200">
      <div className="flex gap-2 max-w-3xl mx-auto">
        <TextArea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          autoSize={{ minRows: 1, maxRows: 5 }}
          className="flex-1"
          disabled={!activeConversationId || !activeDatasource}
        />

        {isStreaming ? (
          <Tooltip title="停止生成">
            <Button
              danger
              icon={<StopOutlined />}
              className="self-end"
              onClick={stopStreaming}
            >
              停止
            </Button>
          </Tooltip>
        ) : (
          <Tooltip title="发送 (Ctrl+Enter)">
            <Button
              type="primary"
              icon={<SendOutlined />}
              className="self-end"
              disabled={!canSend}
              onClick={handleSend}
            >
              发送
            </Button>
          </Tooltip>
        )}
      </div>

      {activeConversationId && (
        <div className="text-center text-xs text-gray-300 mt-1 max-w-3xl mx-auto">
          AI 生成的 SQL 仅限 SELECT 查询，不会修改数据
        </div>
      )}
    </div>
  )
}
