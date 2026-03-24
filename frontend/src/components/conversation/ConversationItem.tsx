import { useState, useRef } from 'react'
import { Input, Popconfirm, message, type InputRef } from 'antd'
import { EditOutlined, DeleteOutlined, CheckOutlined, CloseOutlined } from '@ant-design/icons'
import type { Conversation } from '../../types'
import { useConversationStore } from '../../stores/conversationStore'

interface Props {
  conversation: Conversation
  active: boolean
  onClick: () => void
}

export default function ConversationItem({ conversation, active, onClick }: Props) {
  const [renaming, setRenaming] = useState(false)
  const [renameValue, setRenameValue] = useState('')
  const inputRef = useRef<InputRef>(null)
  const { renameConversation, deleteConversation } = useConversationStore()

  const startRename = (e: React.MouseEvent) => {
    e.stopPropagation()
    setRenameValue(conversation.title)
    setRenaming(true)
    setTimeout(() => inputRef.current?.focus(), 50)
  }

  const confirmRename = async (e?: React.MouseEvent) => {
    e?.stopPropagation()
    const trimmed = renameValue.trim()
    if (trimmed && trimmed !== conversation.title) {
      try {
        await renameConversation(conversation.id, trimmed)
      } catch {
        message.error('重命名失败')
      }
    }
    setRenaming(false)
  }

  const cancelRename = (e?: React.MouseEvent) => {
    e?.stopPropagation()
    setRenaming(false)
  }

  const handleDelete = async (e?: React.MouseEvent) => {
    e?.stopPropagation()
    try {
      await deleteConversation(conversation.id)
    } catch {
      message.error('删除失败')
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') confirmRename()
    if (e.key === 'Escape') cancelRename()
  }

  const dateStr = new Date(conversation.updated_at).toLocaleDateString('zh-CN', {
    month: 'short',
    day: 'numeric',
  })

  return (
    <div
      className={`group flex items-start gap-1 px-2 py-2 rounded-lg cursor-pointer transition-colors ${
        active ? 'bg-blue-50 text-blue-700' : 'hover:bg-gray-100'
      }`}
      onClick={onClick}
    >
      <div className="flex-1 min-w-0">
        {renaming ? (
          <Input
            ref={inputRef}
            size="small"
            value={renameValue}
            onChange={(e) => setRenameValue(e.target.value)}
            onKeyDown={handleKeyDown}
            onClick={(e) => e.stopPropagation()}
            className="text-sm"
          />
        ) : (
          <>
            <div className="text-sm truncate leading-5">{conversation.title}</div>
            <div className="text-xs text-gray-400 mt-0.5">{dateStr}</div>
          </>
        )}
      </div>

      {/* 操作按钮区 */}
      <div className="flex-shrink-0 flex items-center gap-0.5 mt-0.5">
        {renaming ? (
          <>
            <button
              className="p-0.5 text-green-600 hover:text-green-800 bg-transparent border-none cursor-pointer"
              onClick={confirmRename}
            >
              <CheckOutlined style={{ fontSize: 12 }} />
            </button>
            <button
              className="p-0.5 text-gray-400 hover:text-gray-600 bg-transparent border-none cursor-pointer"
              onClick={cancelRename}
            >
              <CloseOutlined style={{ fontSize: 12 }} />
            </button>
          </>
        ) : (
          <div className="opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-0.5">
            <button
              className="p-0.5 text-gray-400 hover:text-blue-500 bg-transparent border-none cursor-pointer"
              onClick={startRename}
              title="重命名"
            >
              <EditOutlined style={{ fontSize: 12 }} />
            </button>
            <Popconfirm
              title="删除此对话？"
              description="对话记录将被永久删除。"
              onConfirm={handleDelete}
              onCancel={(e) => e?.stopPropagation()}
              placement="right"
            >
              <button
                className="p-0.5 text-gray-400 hover:text-red-500 bg-transparent border-none cursor-pointer"
                onClick={(e) => e.stopPropagation()}
                title="删除"
              >
                <DeleteOutlined style={{ fontSize: 12 }} />
              </button>
            </Popconfirm>
          </div>
        )}
      </div>
    </div>
  )
}
