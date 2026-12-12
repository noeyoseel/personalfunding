/**
 * 고마움 카드에서 마지막으로 고른 인사 문구(펀딩별, 이 기기). 주인공용 카드 조회가 없어
 * 다시 열었을 때 고른 문구를 되살리는 데만 씀. 문구 번호 하나뿐이라 개인정보가 아님.
 */
const keyOf = (fundingId: string) => `wishmoa.card-phrase.${fundingId}`
const memory = new Map<string, string>()

export const cardChoice = {
  get(fundingId: string): string | null {
    try {
      return window.localStorage.getItem(keyOf(fundingId)) ?? memory.get(fundingId) ?? null
    } catch {
      return memory.get(fundingId) ?? null
    }
  },
  set(fundingId: string, phraseId: string): void {
    memory.set(fundingId, phraseId)
    try {
      window.localStorage.setItem(keyOf(fundingId), phraseId)
    } catch {
      // 저장 실패 시 메모리 값만 사용
    }
  },
}
