/**
 * 数据源管理 API
 *
 * 接口列表（baseURL = /api）：
 *   GET    /datasources            → Datasource[]
 *   GET    /datasources/active     → Datasource | null
 *   POST   /datasources            → Datasource          body: DatasourceCreateParams
 *   PUT    /datasources/{id}       → Datasource          body: DatasourceUpdateParams
 *   DELETE /datasources/{id}       → 204
 *   POST   /datasources/{id}/test  → TestConnectionResult
 *   POST   /datasources/{id}/activate     → Datasource
 *   POST   /datasources/{id}/sync-schema  → SyncSchemaResult
 */
import api from './api'
import type {
  Datasource,
  DatasourceCreateParams,
  DatasourceUpdateParams,
  TestConnectionResult,
  SyncSchemaResult,
} from '../types'

/** 获取所有数据源列表（按创建时间升序） */
export async function listDatasources(): Promise<Datasource[]> {
  const res = await api.get<Datasource[]>('/datasources')
  return res.data
}

/** 获取当前活跃数据源（无活跃返回 null） */
export async function getActiveDatasource(): Promise<Datasource | null> {
  const res = await api.get<Datasource | null>('/datasources/active')
  return res.data
}

/** 添加新数据源（后端自动测试连接，失败返回 400） */
export async function createDatasource(params: DatasourceCreateParams): Promise<Datasource> {
  const res = await api.post<Datasource>('/datasources', params)
  return res.data
}

/** 更新数据源配置（password 可选，不传则不修改） */
export async function updateDatasource(
  id: string,
  params: DatasourceUpdateParams,
): Promise<Datasource> {
  const res = await api.put<Datasource>(`/datasources/${id}`, params)
  return res.data
}

/** 删除数据源（演示库 is_demo=true 会返回 400） */
export async function deleteDatasource(id: string): Promise<void> {
  await api.delete(`/datasources/${id}`)
}

/**
 * 测试数据源连接（使用已保存的连接信息）
 *
 * 返回 { success: boolean, message: string }
 * 副作用：后端会同步更新 status 字段为 "connected" 或 "error"
 */
export async function testDatasourceConnection(id: string): Promise<TestConnectionResult> {
  const res = await api.post<TestConnectionResult>(`/datasources/${id}/test`)
  return res.data
}

/**
 * 切换全局活跃数据源
 *
 * 后端将所有 is_active=true 改为 false，再将指定 id 设为 true
 * 返回更新后的 Datasource
 */
export async function activateDatasource(id: string): Promise<Datasource> {
  const res = await api.post<Datasource>(`/datasources/${id}/activate`)
  return res.data
}

/**
 * 手动触发 Schema 同步 + FAISS 索引重建（后台任务，立即返回）
 *
 * 返回 { message: string, datasource_id: string }
 */
export async function syncSchema(id: string): Promise<SyncSchemaResult> {
  const res = await api.post<SyncSchemaResult>(`/datasources/${id}/sync-schema`)
  return res.data
}
