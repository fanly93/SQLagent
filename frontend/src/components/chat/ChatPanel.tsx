import { DatabaseOutlined, ExclamationCircleOutlined } from '@ant-design/icons'
import { Alert } from 'antd'
import MessageList from './MessageList'
import ChatInput from './ChatInput'
import { useConversationStore } from '../../stores/conversationStore'
import { useDatasourceStore } from '../../stores/datasourceStore'

export default function ChatPanel() {
  const { activeConversationId } = useConversationStore()
  const { activeDatasource } = useDatasourceStore()

  return (
    <div className="flex flex-col h-full">
      {/* 顶部数据源信息栏 */}
      <div className="flex items-center gap-2 px-4 py-2 bg-white border-b border-gray-200 text-sm text-gray-500 flex-shrink-0">
        <DatabaseOutlined />
        {activeDatasource ? (
          <span>
            <span className="font-medium text-gray-700">{activeDatasource.name}</span>
            <span className="mx-1 text-gray-300">·</span>
            <span className="font-mono text-xs">{activeDatasource.database_name}</span>
            <span className="mx-1 text-gray-300">@</span>
            <span className="text-xs">{activeDatasource.host}:{activeDatasource.port}</span>
          </span>
        ) : (
          <span className="text-orange-400 flex items-center gap-1">
            <ExclamationCircleOutlined />
            未选择数据源，请在左侧选择
          </span>
        )}
      </div>

      {/* 无数据源警告条 */}
      {!activeDatasource && (
        <Alert
          title="请先在左侧选择或添加一个数据源，才能开始智能问数"
          type="warning"
          showIcon
          className="mx-4 mt-3 flex-shrink-0"
        />
      )}

      {/* 消息列表区域 */}
      <MessageList
        emptySlot={
          activeConversationId ? undefined : (
            <div className="text-center text-gray-400">
              <div className="text-4xl mb-3">💬</div>
              <div className="text-base font-medium mb-1">开始一段对话</div>
              <div className="text-sm">在左侧点击「新建对话」或选择历史对话</div>
            </div>
          )
        }
      />

      {/* 底部输入区 */}
      <ChatInput />
    </div>
  )
}
