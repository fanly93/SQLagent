import { Select, message } from 'antd'
import { DatabaseOutlined } from '@ant-design/icons'
import { useDatasourceStore } from '../../stores/datasourceStore'

interface Props {
  onManage: () => void
}

export default function DatasourceSelector({ onManage }: Props) {
  const { datasources, activeDatasource, activateDatasource } = useDatasourceStore()

  const handleChange = async (id: string) => {
    try {
      await activateDatasource(id)
      const ds = datasources.find((d) => d.id === id)
      message.success(`已切换至：${ds?.name ?? id}`)
    } catch (e) {
      message.error(String(e))
    }
  }

  const options = datasources.map((ds) => ({
    label: (
      <span className="flex items-center gap-1">
        <DatabaseOutlined />
        <span className="truncate max-w-[140px]">{ds.name}</span>
        {ds.is_demo && (
          <span className="text-xs text-blue-400 ml-1">[演示]</span>
        )}
      </span>
    ),
    value: ds.id,
  }))

  return (
    <div>
      <div className="text-xs text-gray-400 mb-1 flex items-center gap-1">
        <DatabaseOutlined />
        当前数据源
      </div>
      <Select
        className="w-full"
        placeholder="请选择数据源"
        value={activeDatasource?.id ?? undefined}
        options={options}
        onChange={handleChange}
        popupMatchSelectWidth={false}
      />
      <button
        className="text-xs text-blue-500 hover:text-blue-700 mt-1 cursor-pointer bg-transparent border-none p-0"
        onClick={onManage}
      >
        管理数据源 →
      </button>
    </div>
  )
}
