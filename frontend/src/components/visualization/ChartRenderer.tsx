import { useState, useMemo, useEffect } from 'react'
import { Button, Space, Tooltip } from 'antd'
import { BarChartOutlined, LineChartOutlined, PieChartOutlined } from '@ant-design/icons'
import ReactECharts from 'echarts-for-react'
import ErrorBoundary from '../common/ErrorBoundary'
import type { ChartData } from '../../types'

type ChartType = 'bar' | 'line' | 'pie'

interface Props {
  chart: ChartData
}

// ── 格式转换 ──────────────────────────────────────────────────────────────────

type EChartsOption = Record<string, unknown>
type SeriesItem = Record<string, unknown>
type PieDataItem = { name: string; value: number }

/**
 * 在三种图表类型之间做数据格式转换，避免直接改 type 导致数据结构不兼容。
 *
 * 转换规则：
 *  pie   → bar/line : 从 series[0].data({name,value}[]) 提取 xAxis + data[]
 *  bar/line → pie   : 从 xAxis.data + series[0].data[] 组合成 {name,value}[]
 *  bar   ↔ line     : 只改 series[].type，坐标轴不变
 */
function convertChartOption(
  option: EChartsOption,
  fromType: ChartType,
  toType: ChartType,
): EChartsOption {
  if (fromType === toType) return option

  const series = option.series
  if (!Array.isArray(series) || series.length === 0) return option
  const s0 = series[0] as SeriesItem

  // ── pie → bar / line ─────────────────────────────────────────────────────
  if (fromType === 'pie') {
    const pieData = (s0.data ?? []) as PieDataItem[]
    const xData = pieData.map((d) => d.name)
    const values = pieData.map((d) => d.value)

    return {
      ...option,
      xAxis: { type: 'category', data: xData, axisLabel: { rotate: xData.length > 6 ? 30 : 0 } },
      yAxis: { type: 'value' },
      tooltip: { trigger: 'axis' },
      series: [
        {
          ...s0,
          type: toType,
          data: values,
          // 清除饼图专用字段
          radius: undefined,
          center: undefined,
          label: undefined,
          labelLine: undefined,
        },
      ],
    }
  }

  // ── bar / line → pie ─────────────────────────────────────────────────────
  if (toType === 'pie') {
    const xAxis = option.xAxis as EChartsOption | undefined
    const xData = (Array.isArray(xAxis?.data) ? xAxis!.data : []) as string[]
    const values = (s0.data ?? []) as (number | null)[]

    const pieData: PieDataItem[] = xData.map((name, i) => ({
      name,
      value: values[i] ?? 0,
    }))

    return {
      ...option,
      xAxis: undefined,
      yAxis: undefined,
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      series: [
        {
          ...s0,
          type: 'pie',
          radius: '65%',
          center: ['50%', '55%'],
          data: pieData,
          label: { formatter: '{b}\n{c} ({d}%)' },
        },
      ],
    }
  }

  // ── bar ↔ line ───────────────────────────────────────────────────────────
  return {
    ...option,
    series: series.map((s) => ({ ...(s as SeriesItem), type: toType })),
  }
}

// ── 组件 ──────────────────────────────────────────────────────────────────────

const TYPE_BUTTONS: { type: ChartType; icon: React.ReactNode; label: string }[] = [
  { type: 'bar', icon: <BarChartOutlined />, label: '柱状图' },
  { type: 'line', icon: <LineChartOutlined />, label: '折线图' },
  { type: 'pie', icon: <PieChartOutlined />, label: '饼图' },
]

function ChartRendererInner({ chart }: Props) {
  const [activeType, setActiveType] = useState<ChartType>(chart.type)

  // 新图表到来时重置为后端推荐类型
  useEffect(() => {
    setActiveType(chart.type)
  }, [chart])

  const finalOption = useMemo(() => {
    try {
      const base = chart.option as EChartsOption
      return convertChartOption(base, chart.type, activeType)
    } catch {
      return chart.option as EChartsOption
    }
  }, [chart, activeType])

  return (
    <div className="flex flex-col h-full">
      {/* 图表类型切换 */}
      <div className="flex justify-end mb-2">
        <Space size={4}>
          {TYPE_BUTTONS.map(({ type, icon, label }) => (
            <Tooltip title={label} key={type}>
              <Button
                size="small"
                type={activeType === type ? 'primary' : 'default'}
                icon={icon}
                onClick={() => setActiveType(type)}
              />
            </Tooltip>
          ))}
        </Space>
      </div>

      {/* ECharts 图表（用 key 保证切换类型时彻底重新初始化实例） */}
      <div className="flex-1 min-h-0">
        <ReactECharts
          key={`${chart.type}-${activeType}`}
          option={finalOption}
          style={{ height: '100%', minHeight: 300 }}
          opts={{ renderer: 'canvas' }}
          notMerge
          onChartReady={(instance) => {
            setTimeout(() => instance.resize(), 50)
          }}
        />
      </div>
    </div>
  )
}

/**
 * 带 ErrorBoundary 的图表渲染器
 * ECharts 在遇到不兼容的 option 时会抛出 JS 错误，
 * ErrorBoundary 负责捕获并显示友好提示，防止整个右侧面板白屏。
 */
export default function ChartRenderer({ chart }: Props) {
  // 每次 chart 引用变化时，重置 ErrorBoundary（清除历史错误状态）
  return (
    <ErrorBoundary key={JSON.stringify(chart.option?.title ?? chart.type)}>
      <ChartRendererInner chart={chart} />
    </ErrorBoundary>
  )
}
