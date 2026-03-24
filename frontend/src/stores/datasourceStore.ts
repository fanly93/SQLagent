/**
 * 数据源全局状态 (Zustand)
 *
 * 管理数据源列表、当前活跃数据源，以及 CRUD 操作的加载/错误状态。
 */
import { create } from 'zustand'
import type { Datasource, DatasourceCreateParams, DatasourceUpdateParams } from '../types'
import * as api from '../services/datasourceApi'

interface DatasourceState {
  /** 所有数据源列表 */
  datasources: Datasource[]
  /** 当前全局活跃数据源（null 表示未配置） */
  activeDatasource: Datasource | null
  /** 列表加载中 */
  loading: boolean
  /** 最近一次操作的错误信息 */
  error: string | null

  // ── Actions ──────────────────────────────────────────────────────────────

  /** 拉取所有数据源列表 */
  fetchDatasources: () => Promise<void>
  /** 拉取当前活跃数据源 */
  fetchActiveDatasource: () => Promise<void>
  /** 添加数据源（后端自动测试连接，失败抛异常） */
  addDatasource: (params: DatasourceCreateParams) => Promise<Datasource>
  /** 更新数据源 */
  updateDatasource: (id: string, params: DatasourceUpdateParams) => Promise<Datasource>
  /** 删除数据源 */
  deleteDatasource: (id: string) => Promise<void>
  /**
   * 切换全局活跃数据源
   * 同时更新 activeDatasource 和 datasources 列表中的 is_active 标志
   */
  activateDatasource: (id: string) => Promise<void>
  /** 手动触发 Schema 同步（后台任务，立即返回） */
  syncSchema: (id: string) => Promise<void>
  /** 测试数据源连接（使用已保存的连接信息） */
  testConnection: (id: string) => Promise<{ success: boolean; message: string }>
  /** 清空错误 */
  clearError: () => void
}

export const useDatasourceStore = create<DatasourceState>((set, get) => ({
  datasources: [],
  activeDatasource: null,
  loading: false,
  error: null,

  fetchDatasources: async () => {
    set({ loading: true, error: null })
    try {
      const datasources = await api.listDatasources()
      // 同步更新 activeDatasource（以列表中 is_active=true 的为准）
      const active = datasources.find((ds) => ds.is_active) ?? null
      set({ datasources, activeDatasource: active, loading: false })
    } catch (e) {
      set({ error: String(e), loading: false })
    }
  },

  fetchActiveDatasource: async () => {
    try {
      const activeDatasource = await api.getActiveDatasource()
      set({ activeDatasource })
    } catch (e) {
      set({ error: String(e) })
    }
  },

  addDatasource: async (params) => {
    set({ error: null })
    const ds = await api.createDatasource(params)
    set((state) => ({ datasources: [...state.datasources, ds] }))
    return ds
  },

  updateDatasource: async (id, params) => {
    set({ error: null })
    const updated = await api.updateDatasource(id, params)
    set((state) => ({
      datasources: state.datasources.map((ds) => (ds.id === id ? updated : ds)),
      activeDatasource:
        state.activeDatasource?.id === id ? updated : state.activeDatasource,
    }))
    return updated
  },

  deleteDatasource: async (id) => {
    set({ error: null })
    await api.deleteDatasource(id)
    set((state) => ({
      datasources: state.datasources.filter((ds) => ds.id !== id),
      activeDatasource: state.activeDatasource?.id === id ? null : state.activeDatasource,
    }))
  },

  activateDatasource: async (id) => {
    set({ error: null })
    const activated = await api.activateDatasource(id)
    set((state) => ({
      activeDatasource: activated,
      datasources: state.datasources.map((ds) => ({
        ...ds,
        is_active: ds.id === id,
      })),
    }))
  },

  syncSchema: async (id) => {
    set({ error: null })
    await api.syncSchema(id)
    // 触发后台任务，立即刷新列表以更新 schema_synced_at
    setTimeout(() => get().fetchDatasources(), 3000)
  },

  testConnection: async (id) => {
    return api.testDatasourceConnection(id)
  },

  clearError: () => set({ error: null }),
}))
