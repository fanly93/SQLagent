import { useState } from 'react'
import { Button, Divider, Skeleton, message, Select } from 'antd'
import { PlusOutlined, MessageOutlined, RobotOutlined } from '@ant-design/icons'
import DatasourceSelector from '../datasource/DatasourceSelector'
import DatasourceModal from '../datasource/DatasourceModal'
import ConversationItem from '../conversation/ConversationItem'
import { useConversationStore } from '../../stores/conversationStore'
import { useChatStore } from '../../stores/chatStore'
import type { LLMProvider } from '../../types'

const LLM_OPTIONS: { label: string; value: LLMProvider }[] = [
  { label: 'DeepSeek', value: 'deepseek' },
  { label: 'Qwen（通义千问）', value: 'qwen' },
  { label: 'OpenAI', value: 'openai' },
]

export default function Sidebar() {
  const [modalOpen, setModalOpen] = useState(false)

  const {
    conversations,
    loading,
    activeConversationId,
    selectConversation,
    createConversation,
  } = useConversationStore()

  const { loadHistory, clearMessages, llmProvider, setLLMProvider } = useChatStore()

  const handleNewChat = async () => {
    // 检查列表中是否已存在标题为"新对话"的空白会话（无论当前选中的是哪个）
    const emptyConv = conversations.find((c) => c.title === '新对话')

    if (emptyConv) {
      // 已有空白会话 → 直接跳转，不重复创建
      if (emptyConv.id === activeConversationId) {
        message.info('已在空白对话中，请直接输入问题')
      } else {
        await handleSelectConversation(emptyConv.id)
        message.info('已跳转至已有空白对话')
      }
      return
    }

    try {
      await createConversation()
      clearMessages()
    } catch {
      message.error('新建对话失败，请检查数据源是否已配置')
    }
  }

  const handleSelectConversation = async (id: string) => {
    if (id === activeConversationId) return
    selectConversation(id)
    clearMessages()
    await loadHistory(id)
  }

  return (
    <div className="flex flex-col h-full p-3">
      {/* 数据源切换 */}
      <DatasourceSelector onManage={() => setModalOpen(true)} />
      <DatasourceModal open={modalOpen} onClose={() => setModalOpen(false)} />

      <Divider className="!my-3" />

      {/* 新建对话 */}
      <Button
        type="primary"
        icon={<PlusOutlined />}
        block
        className="mb-3"
        onClick={handleNewChat}
      >
        新建对话
      </Button>

      {/* 会话列表 */}
      <div className="flex-1 overflow-y-auto">
        <div className="text-xs text-gray-400 mb-2 flex items-center gap-1">
          <MessageOutlined />
          历史对话
        </div>

        {loading ? (
          /* 骨架屏：加载中显示占位条 */
          <div className="flex flex-col gap-1 px-1">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="py-1.5 px-2">
                <Skeleton
                  active
                  paragraph={false}
                  title={{ width: i % 3 === 0 ? '65%' : i % 3 === 1 ? '80%' : '55%' }}
                />
              </div>
            ))}
          </div>
        ) : conversations.length === 0 ? (
          <div className="text-xs text-gray-300 text-center py-6">
            暂无对话记录
          </div>
        ) : (
          <div className="flex flex-col gap-0.5">
            {conversations.map((conv) => (
              <ConversationItem
                key={conv.id}
                conversation={conv}
                active={conv.id === activeConversationId}
                onClick={() => handleSelectConversation(conv.id)}
              />
            ))}
          </div>
        )}
      </div>

      {/* 底部模型选择 */}
      <div className="pt-2 border-t border-gray-100">
        <div className="text-xs text-gray-400 mb-1 flex items-center gap-1">
          <RobotOutlined />
          当前模型
        </div>
        <Select
          className="w-full"
          placeholder="后端默认模型"
          allowClear
          value={llmProvider ?? undefined}
          options={LLM_OPTIONS}
          onChange={(v: LLMProvider | undefined) => setLLMProvider(v ?? null)}
          size="small"
        />
      </div>
    </div>
  )
}
