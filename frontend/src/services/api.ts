/**
 * Axios 实例配置
 *
 * baseURL 由 `getApiBaseUrl()` 提供，与 `chatApi` 的 SSE 地址一致。
 * 开发：默认 `/api`，由 vite.config.ts 代理到本地后端。
 * 跨域：构建前设置 `VITE_API_BASE_URL=https://api.example.com/api`
 */
import axios from 'axios'
import { getApiBaseUrl } from '../config/apiBase'

const api = axios.create({
  baseURL: getApiBaseUrl(),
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
