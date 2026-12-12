import axios, { AxiosError } from 'axios'
import { tokenStore } from '@/store'
import type { ApiErrorBody } from '@/types/api'
import { API_CONFIG, getApiBaseUrl } from './config'

export const apiClient = axios.create({
  ...API_CONFIG,
  baseURL: getApiBaseUrl(),
})

apiClient.interceptors.request.use((request) => {
  const token = tokenStore.get()
  if (token) {
    request.headers.Authorization = `Bearer ${token}`
  }
  // 회원 구분은 Authorization 토큰으로만 함(X-Member-Id는 API 진입점이 토큰에서 만들어 서비스에 넘김)
  return request
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorBody>) => {
    // 토큰이 만료되면 저장소를 비움 -> AuthGuard가 로그인 화면으로 보냄
    if (error.response?.status === 401) {
      tokenStore.clear()
    }
    return Promise.reject(error)
  },
)

/** 오류 응답에서 서버 오류 코드를 꺼냄(없으면 null). 코드 -> 안내 문구 매핑은 Phase 2에서 추가 */
export function getErrorCode(error: unknown): string | null {
  return axios.isAxiosError<ApiErrorBody>(error) ? (error.response?.data?.code ?? null) : null
}
