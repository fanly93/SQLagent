import { useMemo } from 'react'
import { Table, Typography, Button, Tooltip } from 'antd'
import { DownloadOutlined, InboxOutlined } from '@ant-design/icons'
import type { QueryData } from '../../types'

const { Text } = Typography

interface Props {
  data: QueryData
}

export default function DataTable({ data }: Props) {
  const { columns, rows } = data

  const tableColumns = useMemo(() =>
    columns.map((col, idx) => ({
      title: col,
      dataIndex: idx,
      key: col,
      ellipsis: true,
      render: (val: string | number | null) => {
        if (val === null || val === undefined) {
          return <Text type="secondary">—</Text>
        }
        return String(val)
      },
    })),
  [columns])

  const tableData = useMemo(() =>
    rows.map((row, rowIdx) => ({
      _key: rowIdx,
      ...Object.fromEntries(row.map((v, colIdx) => [colIdx, v])),
    })),
  [rows])

  const handleDownloadCSV = () => {
    const header = columns.join(',')
    const body = rows
      .map((row) =>
        row
          .map((v) => {
            const str = v === null ? '' : String(v)
            return str.includes(',') || str.includes('"') || str.includes('\n')
              ? `"${str.replace(/"/g, '""')}"`
              : str
          })
          .join(','),
      )
      .join('\n')

    const csv = `\uFEFF${header}\n${body}`
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `query_result_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  // 空结果引导
  if (rows.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3 text-gray-400 py-12">
        <InboxOutlined style={{ fontSize: 40, opacity: 0.4 }} />
        <div className="text-center">
          <div className="text-sm font-medium text-gray-500">查询结果为空</div>
          <div className="text-xs text-gray-400 mt-1">
            共 {columns.length} 列，0 行数据
          </div>
          <div className="text-xs text-gray-300 mt-2 max-w-[220px]">
            请尝试放宽筛选条件、检查时间范围，<br />或确认目标数据是否存在
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col h-full">
      {/* 表头操作栏 */}
      <div className="flex justify-between items-center mb-2">
        <Text type="secondary" className="text-xs">
          共 {rows.length} 行 × {columns.length} 列
        </Text>
        <Tooltip title="下载 CSV">
          <Button size="small" icon={<DownloadOutlined />} onClick={handleDownloadCSV}>
            CSV
          </Button>
        </Tooltip>
      </div>

      {/* 数据表格 */}
      <div className="flex-1 overflow-auto">
        <Table
          columns={tableColumns}
          dataSource={tableData}
          rowKey="_key"
          size="small"
          pagination={{
            pageSize: 20,
            showSizeChanger: false,
            showTotal: (total) => `共 ${total} 行`,
          }}
          scroll={{ x: 'max-content' }}
          bordered
        />
      </div>
    </div>
  )
}
