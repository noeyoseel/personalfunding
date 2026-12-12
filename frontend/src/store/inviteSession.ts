import { createJsonStore } from './createStore'

/**
 * 친구가 초대 링크를 연 동안의 진행 상태(탭 안에서만 유지).
 * 초대 토큰은 주소창에서 숨기므로(HL 7.2.2.1) 여기에 둠. 받을 곳(계좌 · 링크)은 저장하지 않음(NFR-09).
 */
export interface InviteSession {
  token: string | null
  /** 친구가 고른 보탤 금액 */
  planned: number
  /** 송금 앱으로 나간 뒤 돌아오면 "보냈어요" 화면으로 이어 주기 위한 표시 */
  pendingRemit: boolean
  /** 이 화면에서 송금 앱으로 막 나갔음. 돌아오면 한 번만 "보냈어요"로 보내고 지움 */
  leftForRemit: boolean
  /** 고마워요 화면 문구용 */
  thanks: { nickname: string; closed: boolean } | null
}

export const inviteSession = createJsonStore<InviteSession>('session', 'wishmoa.invite', {
  token: null,
  planned: 0,
  pendingRemit: false,
  leftForRemit: false,
  thanks: null,
})
