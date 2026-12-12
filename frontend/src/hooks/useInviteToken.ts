import { inviteSession } from '@/store'

/** 친구 화면에서 쓰는 초대 토큰(주소창에는 없고 이 탭의 저장소에 있음) */
export function useInviteToken(): string | null {
  return inviteSession.use().token
}
