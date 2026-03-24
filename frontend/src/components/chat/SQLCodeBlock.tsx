import { useState } from 'react'
import { Tooltip, message } from 'antd'
import { CopyOutlined, CheckOutlined } from '@ant-design/icons'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism'

interface Props {
  sql: string
}

export default function SQLCodeBlock({ sql }: Props) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(sql)
      setCopied(true)
      message.success('SQL 已复制')
      setTimeout(() => setCopied(false), 2000)
    } catch {
      message.error('复制失败')
    }
  }

  return (
    <div className="relative mt-2 rounded-lg overflow-hidden text-sm">
      {/* 顶栏 */}
      <div className="flex justify-between items-center bg-gray-800 px-3 py-1.5">
        <span className="text-xs text-gray-400 font-mono">SQL</span>
        <Tooltip title={copied ? '已复制' : '复制 SQL'}>
          <button
            className="text-gray-400 hover:text-white bg-transparent border-none cursor-pointer p-0"
            onClick={handleCopy}
          >
            {copied ? (
              <CheckOutlined style={{ fontSize: 13, color: '#52c41a' }} />
            ) : (
              <CopyOutlined style={{ fontSize: 13 }} />
            )}
          </button>
        </Tooltip>
      </div>

      {/* 代码高亮 */}
      <SyntaxHighlighter
        language="sql"
        style={vscDarkPlus}
        customStyle={{
          margin: 0,
          borderRadius: 0,
          padding: '12px 16px',
          fontSize: '13px',
          lineHeight: '1.6',
        }}
        wrapLongLines
      >
        {sql}
      </SyntaxHighlighter>
    </div>
  )
}
