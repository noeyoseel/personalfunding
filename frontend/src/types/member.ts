/** member-api.yaml 스키마 */
export type NextRoute = 'FUNDING_HOME' | 'CLOSED_CORRECTION' | 'GIFT_CREATE'

export interface KakaoLoginRequest {
  code: string
  redirectUri: string
  state?: string
}

export interface KakaoLoginResponse {
  accessToken: string
  tokenType: 'Bearer'
  expiresIn: number
  nickname: string
  nextRoute: NextRoute
  fundingId?: string | null
}
