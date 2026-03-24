import { Component, type ReactNode, type ErrorInfo } from 'react'
import { Button } from 'antd'
import { WarningOutlined, ReloadOutlined } from '@ant-design/icons'

interface Props {
  children: ReactNode
  fallback?: ReactNode
}

interface State {
  hasError: boolean
  errorMessage: string
}

/**
 * React 错误边界
 * 包裹 ECharts 等可能抛出运行时错误的组件，防止错误向上传播导致白屏。
 */
export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, errorMessage: '' }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, errorMessage: error.message }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.warn('[ErrorBoundary] 组件渲染错误:', error, info.componentStack)
  }

  handleReset = () => {
    this.setState({ hasError: false, errorMessage: '' })
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback

      return (
        <div className="flex flex-col items-center justify-center h-full gap-3 text-gray-400 p-4">
          <WarningOutlined style={{ fontSize: 32, color: '#faad14' }} />
          <div className="text-sm text-center">
            <div className="font-medium text-gray-500 mb-1">图表渲染出错</div>
            <div className="text-xs text-gray-300 font-mono break-all max-w-xs">
              {this.state.errorMessage}
            </div>
          </div>
          <Button size="small" icon={<ReloadOutlined />} onClick={this.handleReset}>
            重试
          </Button>
        </div>
      )
    }

    return this.props.children
  }
}
