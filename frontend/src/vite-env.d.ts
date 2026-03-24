/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 后端 API 根路径，如 `https://api.example.com/api`；未设则 `/api` */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
