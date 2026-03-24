import { useState } from 'react'
import { Spin } from 'antd'
import { LoadingOutlined, BulbOutlined, DownOutlined, UpOutlined } from '@ant-design/icons'
import type { ThinkingData } from '../../types'

const STEP_LABELS: Record<string, string> = {
  load_context: '加载上下文',
  sql_generation: '生成 SQL',
  sql_validation: '校验 SQL',
  executing_sql: '执行查询',
  fixing_sql: '修复 SQL',
  interpreting: '解读结果',
}

interface Props {
  steps: ThinkingData[]
  streaming: boolean
}

export default function ThinkingIndicator({ steps, streaming }: Props) {
  const [expanded, setExpanded] = useState(false)

  if (steps.length === 0 && !streaming) return null

  const lastStep = steps[steps.length - 1]
  const label = lastStep ? (STEP_LABELS[lastStep.step] ?? lastStep.step) : '思考中'

  return (
    <div className="mb-2">
      {/* 折叠头 */}
      <button
        className="flex items-center gap-2 text-xs text-gray-400 hover:text-gray-600 bg-transparent border-none cursor-pointer p-0"
        onClick={() => setExpanded((v) => !v)}
      >
        {streaming ? (
          <Spin indicator={<LoadingOutlined style={{ fontSize: 12 }} spin />} />
        ) : (
          <BulbOutlined style={{ fontSize: 12, color: '#52c41a' }} />
        )}
        <span>{streaming ? `正在${label}...` : `思考完成（${steps.length} 步）`}</span>
        {steps.length > 0 && (
          expanded ? <UpOutlined style={{ fontSize: 10 }} /> : <DownOutlined style={{ fontSize: 10 }} />
        )}
      </button>

      {/* 展开的步骤列表 */}
      {expanded && steps.length > 0 && (
        <div className="mt-1 pl-5 border-l-2 border-gray-100">
          {steps.map((s, i) => (
            <div key={i} className="flex items-start gap-1 py-0.5">
              <span className="text-xs text-gray-300 w-4 shrink-0">{i + 1}.</span>
              <div className="text-xs text-gray-400">
                <span className="font-medium text-gray-500">
                  {STEP_LABELS[s.step] ?? s.step}
                </span>
                {' — '}
                {s.message}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

