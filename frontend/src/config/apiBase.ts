/**
 * 后端 API 根路径（无末尾斜杠）。
 *
 * - 未设置或为空时默认 `/api`：开发环境由 Vite 代理到 `localhost:8001`。
 * - 跨域部署时在构建前设置环境变量，例如：
 *   `VITE_API_BASE_URL=https://api.example.com/api`
 *
 * Axios（api.ts）与 SSE（chatApi.ts）均通过此函数拼接请求地址，保证行为一致。
 */
export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL
  if (raw === undefined || raw === null) {
    return '/api'
  }
  const trimmed = String(raw).trim()
  if (trimmed === '') {
    return '/api'
  }
  return trimmed.replace(/\/+$/, '')
}

/** POST 自然语言查询（SSE）完整 URL */
export function getChatUrl(): string {
  return `${getApiBaseUrl()}/chat`
}
