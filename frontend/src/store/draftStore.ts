import { DRAFT_TTL_MS } from '@/config/policy'

/**
 * 선물 올리기 임시 내용: 글자 항목과 업로드가 끝난 photoKey만 24시간 보관(HL 6.1.2).
 * 사진 파일 자체와 받을 곳 · 금액 합계는 저장하지 않음.
 */
export interface GiftDraft {
  name: string
  price: string
  shopUrl: string
  photoKey: string | null
  photoUrl: string | null
  savedAt: number
}

const KEY = 'wishmoa.gift-draft'
let memory: GiftDraft | null = null

export const draftStore = {
  get(): GiftDraft | null {
    let found: GiftDraft | null = memory
    try {
      const raw = window.localStorage.getItem(KEY)
      if (raw) found = JSON.parse(raw) as GiftDraft
    } catch {
      found = memory
    }
    if (found && Date.now() - found.savedAt > DRAFT_TTL_MS) {
      draftStore.clear()
      return null
    }
    return found
  },
  set(value: Omit<GiftDraft, 'savedAt'>): void {
    memory = { ...value, savedAt: Date.now() }
    try {
      window.localStorage.setItem(KEY, JSON.stringify(memory))
    } catch {
      // 저장 실패 시 메모리 값만 사용
    }
  },
  clear(): void {
    memory = null
    try {
      window.localStorage.removeItem(KEY)
    } catch {
      // 지울 것이 없음
    }
  },
}
