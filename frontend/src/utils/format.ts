const DAYS = ['일', '월', '화', '수', '목', '금', '토'] as const

export const won = (n: number | null | undefined): string => `${(n ?? 0).toLocaleString('ko-KR')}원`

/** 입력 글자에서 숫자만 뽑음 */
export const toNumber = (v: string): number => Number.parseInt(v.replace(/[^0-9]/g, ''), 10) || 0

/** 입력 칸용: 숫자만 남기고 세 자리 쉼표 */
export const formatMoneyInput = (v: string): string => {
  const n = toNumber(v)
  return n ? n.toLocaleString('ko-KR') : ''
}

/** 30000 -> "3만", 15000 -> "1.5만" */
export const man = (n: number): string =>
  n >= 10_000
    ? `${(n / 10_000).toLocaleString('ko-KR', { maximumFractionDigits: 1 })}만`
    : n.toLocaleString('ko-KR')

const pad = (n: number): string => (n < 10 ? `0${n}` : `${n}`)

/** Date -> "2026-12-11" (내 휴대폰 시간대 기준) */
export const toIsoDate = (d: Date): string => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`

/** "2026-12-11" -> "12월 11일 (금)" */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(`${iso}T00:00`)
  return `${d.getMonth() + 1}월 ${d.getDate()}일 (${DAYS[d.getDay()]})`
}

/** ISO 시각 -> "12월 18일 (금) 23:59" */
export function formatDeadline(iso: string | null | undefined): string {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getMonth() + 1}월 ${d.getDate()}일 (${DAYS[d.getDay()]}) ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** ISO 시각 -> datetime-local 입력값 "2026-12-18T23:59" */
export function toDatetimeLocal(iso: string): string {
  const d = new Date(iso)
  return `${toIsoDate(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** 생일(YYYY-MM-DD) 전날 23:59 를 datetime-local 값으로(기본 마감) */
export function defaultDeadlineFor(birthday: string): string {
  const d = new Date(`${birthday}T00:00`)
  d.setDate(d.getDate() - 1)
  return `${toIsoDate(d)}T23:59`
}

/** 마감까지 남은 날. 지났으면 0 이하 */
export function daysUntil(iso: string | null | undefined): number | null {
  if (!iso) return null
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000)
}

export function ddayLabel(iso: string | null | undefined, ended: boolean): string {
  if (ended) return '끝났어요'
  const d = daysUntil(iso)
  if (d === null) return ''
  return d <= 0 ? '오늘 마감' : `마감까지 D-${d}`
}
