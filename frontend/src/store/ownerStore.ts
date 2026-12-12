import { createJsonStore } from './createStore'

/** 주인공 정보: 카카오 닉네임과 내 펀딩 ID(둘 다 개인 식별 위험이 낮은 값. 받을 곳 · 금액은 저장하지 않음) */
export interface OwnerState {
  nickname: string
  fundingId: string | null
}

export const ownerStore = createJsonStore<OwnerState>('local', 'wishmoa.owner', { nickname: '', fundingId: null })
