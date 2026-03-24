/**
 * Axios 实例配置
 *
 * baseURL 在开发环境通过 vite.config.ts 代理到 http://localhost:8001
 * 生产环境可通过环境变量 VITE_API_BASE_URL 覆盖
 */
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api',
  timeout: 30_000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 响应拦截器：统一错误格式
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.detail ??
      error.response?.data?.message ??
      error.message ??
      '请求失败，请稍后重试'
    return Promise.reject(new Error(String(message)))
  },
)

export default api
