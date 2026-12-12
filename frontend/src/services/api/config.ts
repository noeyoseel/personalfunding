import { getRuntimeConfig } from '@/config/runtime'

export const API_CONFIG = {
  timeout: 10_000,
  headers: { 'Content-Type': 'application/json' },
} as const

/** API 진입 주소(HL: API Gateway 한 곳). 경로 앞의 /api/v1은 각 서비스 파일이 붙임 */
export function getApiBaseUrl(): string {
  return getRuntimeConfig().API_BASE_URL
}
