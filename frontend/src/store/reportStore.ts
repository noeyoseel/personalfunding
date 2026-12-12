import { REPORT_TTL_MS } from '@/config/policy'

/**
 * 친구가 "보냈어요"를 알린 기록(신고 ID · 수정 토큰). 초대 토큰별 키, 30일 뒤 정리(HL 6.1.2).
 * 같은 휴대폰에서만 자기 신고를 고칠 수 있게 함.
 */
export interface StoredReport {
  reportId: string
  editToken: string | null
  nickname: string
  amount: number
  savedAt: number
}

const keyOf = (token: string) => `wishmoa.report.${token}`
const memory = new Map<string, StoredReport>()

export const reportStore = {
  get(token: string): StoredReport | null {
    let raw: string | null = null
    try {
      raw = window.localStorage.getItem(keyOf(token))
    } catch {
      raw = null
    }
    const found: StoredReport | null = raw ? (JSON.parse(raw) as StoredReport) : (memory.get(token) ?? null)
    if (!found) return null
    if (Date.now() - found.savedAt > REPORT_TTL_MS) {
      reportStore.clear(token)
      return null
    }
    return found
  },
  set(token: string, value: Omit<StoredReport, 'savedAt'>): void {
    const stored: StoredReport = { ...value, savedAt: Date.now() }
    memory.set(token, stored)
    try {
      window.localStorage.setItem(keyOf(token), JSON.stringify(stored))
    } catch {
      // 저장 실패 시 메모리 값만 사용
    }
  },
  clear(token: string): void {
    memory.delete(token)
    try {
      window.localStorage.removeItem(keyOf(token))
    } catch {
      // 지울 것이 없음
    }
  },
}
