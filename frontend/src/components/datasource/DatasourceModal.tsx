import { useState } from 'react'
import {
  Modal,
  Form,
  Input,
  InputNumber,
  Button,
  Tag,
  Tooltip,
  Popconfirm,
  message,
  Spin,
  Badge,
  Typography,
} from 'antd'
import {
  PlusOutlined,
  EditOutlined,
  DeleteOutlined,
  CheckCircleOutlined,
  ReloadOutlined,
  ArrowLeftOutlined,
  ApiOutlined,
  DatabaseOutlined,
} from '@ant-design/icons'
import type { Datasource, DatasourceCreateParams } from '../../types'
import { useDatasourceStore } from '../../stores/datasourceStore'

const { Text } = Typography

type Mode = 'list' | 'add' | 'edit'

const STATUS_CONFIG = {
  connected: { color: 'success' as const, text: '已连接' },
  disconnected: { color: 'default' as const, text: '未连接' },
  error: { color: 'error' as const, text: '连接错误' },
}

interface Props {
  open: boolean
  onClose: () => void
}

export default function DatasourceModal({ open, onClose }: Props) {
  const [form] = Form.useForm<DatasourceCreateParams>()
  const [mode, setMode] = useState<Mode>('list')
  const [editingDs, setEditingDs] = useState<Datasource | null>(null)
  const [testLoading, setTestLoading] = useState(false)
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null)
  const [submitLoading, setSubmitLoading] = useState(false)

  const {
    datasources,
    addDatasource,
    updateDatasource,
    deleteDatasource,
    activateDatasource,
    testConnection,
    syncSchema,
    loading,
  } = useDatasourceStore()

  const handleClose = () => {
    setMode('list')
    setEditingDs(null)
    setTestResult(null)
    form.resetFields()
    onClose()
  }

  const handleAdd = () => {
    setEditingDs(null)
    setTestResult(null)
    form.resetFields()
    form.setFieldValue('port', 3306)
    setMode('add')
  }

  const handleEdit = (ds: Datasource) => {
    setEditingDs(ds)
    setTestResult(null)
    form.setFieldsValue({
      name: ds.name,
      host: ds.host,
      port: ds.port,
      username: ds.username,
      password: '',
      database_name: ds.database_name,
      description: ds.description ?? '',
    })
    setMode('edit')
  }

  const handleBack = () => {
    setMode('list')
    setEditingDs(null)
    setTestResult(null)
    form.resetFields()
  }

  const handleTest = async () => {
    if (!editingDs) return
    setTestLoading(true)
    setTestResult(null)
    try {
      const result = await testConnection(editingDs.id)
      setTestResult(result)
    } catch (e) {
      setTestResult({ success: false, message: String(e) })
    } finally {
      setTestLoading(false)
    }
  }

  const handleActivate = async (id: string) => {
    try {
      await activateDatasource(id)
      message.success('已切换活跃数据源')
    } catch (e) {
      message.error(String(e))
    }
  }

  const handleSyncSchema = async (id: string) => {
    try {
      await syncSchema(id)
      message.info('Schema 同步已在后台启动，约 30 秒后完成')
    } catch (e) {
      message.error(String(e))
    }
  }

  const handleDelete = async (id: string) => {
    try {
      await deleteDatasource(id)
      message.success('已删除数据源')
    } catch (e) {
      message.error(String(e))
    }
  }

  const handleSubmit = async () => {
    let values: DatasourceCreateParams
    try {
      values = await form.validateFields()
    } catch {
      return
    }

    setSubmitLoading(true)
    try {
      if (mode === 'add') {
        await addDatasource(values)
        message.success('数据源添加成功，正在后台构建 Schema 索引...')
      } else if (editingDs) {
        const patch: Partial<DatasourceCreateParams> = { ...values }
        if (!patch.password) patch.password = undefined
        await updateDatasource(editingDs.id, patch)
        message.success('数据源已更新')
      }
      handleBack()
    } catch (e) {
      message.error(String(e))
    } finally {
      setSubmitLoading(false)
    }
  }

  // ── 渲染列表 ──────────────────────────────────────────────────────────────

  const renderList = () => (
    <>
      <div className="flex justify-between items-center mb-4">
        <Text type="secondary" className="text-sm">
          共 {datasources.length} 个数据源
        </Text>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>
          添加数据源
        </Button>
      </div>

      <Spin spinning={loading}>
        <div className="flex flex-col gap-2">
          {datasources.length === 0 && (
            <div className="text-center text-gray-400 py-8 text-sm">
              暂无数据源，点击上方按钮添加
            </div>
          )}
          {datasources.map((ds) => {
            const statusCfg = STATUS_CONFIG[ds.status] ?? STATUS_CONFIG.disconnected
            return (
              <div
                key={ds.id}
                className="flex items-center gap-3 px-3 py-3 rounded-lg border border-gray-100 hover:border-blue-200 hover:bg-blue-50/30 transition-colors"
              >
                {/* 图标 */}
                <DatabaseOutlined
                  style={{ fontSize: 20, color: ds.is_active ? '#1677ff' : '#8c8c8c', flexShrink: 0 }}
                />

                {/* 信息 */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="font-medium text-sm">{ds.name}</span>
                    {ds.is_demo && <Tag color="blue" className="!text-xs !m-0">演示</Tag>}
                    {ds.is_active && <Tag color="green" className="!text-xs !m-0">当前</Tag>}
                  </div>
                  <div className="text-xs text-gray-400 mt-0.5 truncate">
                    {ds.username}@{ds.host}:{ds.port}/{ds.database_name}
                  </div>
                  <div className="flex items-center gap-1 mt-0.5">
                    <Badge status={statusCfg.color} />
                    <span className="text-xs text-gray-400">{statusCfg.text}</span>
                    {ds.schema_synced_at && (
                      <span className="text-xs text-gray-300 ml-1">· Schema 已同步</span>
                    )}
                  </div>
                </div>

                {/* 操作按钮 */}
                <div className="flex items-center gap-1 flex-shrink-0">
                  <Tooltip title={ds.is_active ? '当前使用中' : '切换为活跃数据源'}>
                    <Button
                      size="small"
                      type={ds.is_active ? 'primary' : 'default'}
                      icon={<CheckCircleOutlined />}
                      disabled={ds.is_active}
                      onClick={() => handleActivate(ds.id)}
                    />
                  </Tooltip>
                  <Tooltip title="刷新 Schema">
                    <Button
                      size="small"
                      icon={<ReloadOutlined />}
                      onClick={() => handleSyncSchema(ds.id)}
                    />
                  </Tooltip>
                  <Tooltip title="编辑">
                    <Button
                      size="small"
                      icon={<EditOutlined />}
                      onClick={() => handleEdit(ds)}
                    />
                  </Tooltip>
                  <Tooltip title={ds.is_demo ? '演示库不可删除' : '删除'}>
                    <Popconfirm
                      title="确认删除该数据源？"
                      description="删除后将无法恢复，相关会话不受影响。"
                      onConfirm={() => handleDelete(ds.id)}
                      disabled={ds.is_demo}
                    >
                      <Button
                        size="small"
                        danger
                        icon={<DeleteOutlined />}
                        disabled={ds.is_demo}
                      />
                    </Popconfirm>
                  </Tooltip>
                </div>
              </div>
            )
          })}
        </div>
      </Spin>
    </>
  )

  // ── 渲染表单 ──────────────────────────────────────────────────────────────

  const renderForm = () => (
    <>
      <div className="flex items-center gap-2 mb-4">
        <Button icon={<ArrowLeftOutlined />} type="text" onClick={handleBack} />
        <span className="font-medium">
          {mode === 'add' ? '添加数据源' : `编辑：${editingDs?.name}`}
        </span>
      </div>

      <Form form={form} layout="vertical" requiredMark={false}>
        <Form.Item
          label="数据源名称"
          name="name"
          rules={[{ required: true, message: '请输入数据源名称' }]}
        >
          <Input placeholder="如：生产电商库" maxLength={100} />
        </Form.Item>

        <div className="flex gap-3">
          <Form.Item
            label="主机地址"
            name="host"
            className="flex-1"
            rules={[{ required: true, message: '请输入主机地址' }]}
          >
            <Input placeholder="localhost 或 IP 地址" />
          </Form.Item>
          <Form.Item label="端口" name="port" style={{ width: 100 }}>
            <InputNumber min={1} max={65535} style={{ width: '100%' }} />
          </Form.Item>
        </div>

        <div className="flex gap-3">
          <Form.Item
            label="用户名"
            name="username"
            className="flex-1"
            rules={[{ required: true, message: '请输入用户名' }]}
          >
            <Input placeholder="root" />
          </Form.Item>
          <Form.Item
            label={mode === 'edit' ? '密码（留空不修改）' : '密码'}
            name="password"
            className="flex-1"
            rules={mode === 'add' ? [{ required: true, message: '请输入密码' }] : []}
          >
            <Input.Password placeholder={mode === 'edit' ? '不修改请留空' : '请输入密码'} />
          </Form.Item>
        </div>

        <Form.Item
          label="数据库名"
          name="database_name"
          rules={[{ required: true, message: '请输入数据库名' }]}
        >
          <Input placeholder="your_database" />
        </Form.Item>

        <Form.Item label="描述（可选）" name="description">
          <Input.TextArea rows={2} placeholder="数据源用途说明" />
        </Form.Item>
      </Form>

      {testResult && (
        <div
          className={`px-3 py-2 rounded text-sm mb-3 ${
            testResult.success
              ? 'bg-green-50 text-green-700 border border-green-200'
              : 'bg-red-50 text-red-700 border border-red-200'
          }`}
        >
          {testResult.success ? '✅ ' : '❌ '}{testResult.message}
        </div>
      )}

      <div className="flex gap-2 justify-end">
        {mode === 'edit' && (
          <Button icon={<ApiOutlined />} loading={testLoading} onClick={handleTest}>
            测试连接
          </Button>
        )}
        <Button onClick={handleBack}>取消</Button>
        <Button type="primary" loading={submitLoading} onClick={handleSubmit}>
          {mode === 'add' ? '添加' : '保存'}
        </Button>
      </div>
    </>
  )

  return (
    <Modal
      title="数据源管理"
      open={open}
      onCancel={handleClose}
      footer={null}
      width={600}
      destroyOnHidden
    >
      {mode === 'list' ? renderList() : renderForm()}
    </Modal>
  )
}
