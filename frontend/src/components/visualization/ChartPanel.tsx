import { Tabs } from 'antd'
import { BarChartOutlined, TableOutlined } from '@ant-design/icons'
import ChartRenderer from './ChartRenderer'
import DataTable from './DataTable'
import { useChatStore } from '../../stores/chatStore'

const EmptyPlaceholder = ({ icon, text }: { icon: string; text: string }) => (
  <div className="flex flex-col items-center justify-center h-64 text-gray-300 select-none">
    <div className="text-5xl mb-3">{icon}</div>
    <div className="text-sm">{text}</div>
  </div>
)

export default function ChartPanel() {
  const { currentChart, currentQueryData } = useChatStore()

  const hasChart = !!currentChart
  const hasData = !!currentQueryData

  return (
    <div className="flex flex-col h-full px-3 pt-3 pb-2">
      <div className="text-sm font-medium mb-2 flex items-center gap-2 text-gray-700 flex-shrink-0">
        <BarChartOutlined />
        数据可视化
      </div>

      <div className="flex-1 min-h-0">
        <Tabs
          size="small"
          items={[
            {
              key: 'chart',
              label: (
                <span className="flex items-center gap-1">
                  <BarChartOutlined />
                  图表
                </span>
              ),
              children: (
                <div style={{ height: 'calc(100vh - 180px)' }}>
                  {hasChart ? (
                    <ChartRenderer chart={currentChart!} />
                  ) : (
                    <EmptyPlaceholder icon="📊" text="查询后自动渲染图表" />
                  )}
                </div>
              ),
            },
            {
              key: 'table',
              label: (
                <span className="flex items-center gap-1">
                  <TableOutlined />
                  数据表
                  {hasData && (
                    <span className="text-xs text-blue-500 ml-1">
                      ({currentQueryData!.rows.length})
                    </span>
                  )}
                </span>
              ),
              children: (
                <div style={{ height: 'calc(100vh - 180px)', overflow: 'auto' }}>
                  {hasData ? (
                    <DataTable data={currentQueryData!} />
                  ) : (
                    <EmptyPlaceholder icon="📋" text="查询后展示原始数据" />
                  )}
                </div>
              ),
            },
          ]}
        />
      </div>
    </div>
  )
}
