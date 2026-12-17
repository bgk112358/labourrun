import axios from 'axios'
import { ElMessage } from 'element-plus'

declare module 'axios' {
  export interface AxiosRequestConfig {
    silentError?: boolean
  }
}

const TOKEN_KEY = 'admin_token'
const PROFILE_KEY = 'admin_profile'

const http = axios.create({
  baseURL: '/admin/v1',
  timeout: 20000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    // 文件下载直接返回 response，由调用方处理 Blob 和响应头
    if (response.config.responseType === 'blob') return response
    const body = response.data
    if (body && typeof body.code === 'number' && body.code !== 0) {
      if (!response.config.silentError) {
        ElMessage.error(body.message || '请求失败')
      }
      const error = new Error(body.message || '请求失败') as Error & { data?: unknown }
      error.data = body.data
      return Promise.reject(error)
    }
    response.data = body?.data
    return response
  },
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(PROFILE_KEY)
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    const message = error.response?.data?.message || error.message || '网络错误'
    if (!error.config?.silentError) {
      ElMessage.error(message)
    }
    return Promise.reject(error)
  },
)

export { TOKEN_KEY, PROFILE_KEY }
export default http
