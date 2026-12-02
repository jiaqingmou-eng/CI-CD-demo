import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// 审批前端：开发端口 5174，/api 代理到 FastAPI 后端 8000
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
