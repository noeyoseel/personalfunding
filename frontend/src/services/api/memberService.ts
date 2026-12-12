import type { KakaoLoginRequest, KakaoLoginResponse } from '@/types/member'
import { apiClient } from './client'

export const memberService = {
  loginWithKakao: (body: KakaoLoginRequest) =>
    apiClient.post<KakaoLoginResponse>('/api/v1/members/auth/kakao', body).then((r) => r.data),
  withdrawMember: () => apiClient.delete<void>('/api/v1/members/me').then((r) => r.data),
}
