import type { AppliedRule, RulesSummary, ShortfallRule, SurplusRule } from '@/types/funding'

/** 기준 문구: 주인공 화면용(mine)과 친구 화면용(friend). 프로토타입 RULE 표와 같은 글자 */
export const SHORT_TEXT: Record<ShortfallRule, { mine: string; friend: (host: string) => string; label: string }> = {
  OWNER_COVERS: {
    mine: '모자라면: 남은 금액은 내가 채워요',
    friend: (host) => `모자라면 ${host} 님이 채워서 원래 선물을 사요.`,
    label: '남은 금액은 내가 채워서 원래 선물을 살게요',
  },
  SWITCH_GIFT: {
    mine: '모자라면: 모인 만큼에 맞는 선물로 바꿔요',
    friend: () => '모자라면 모인 만큼에 맞는 다른 선물로 바꿔요.',
    label: '모인 만큼에 맞는 다른 선물로 바꾸고 마무리 카드에 알릴게요',
  },
}

export const OVER_TEXT: Record<SurplusRule, { mine: string; friend: (host: string) => string; label: string }> = {
  SPEND_ON_GIFT: {
    mine: '남으면: 선물에 같이 써요',
    friend: () => '남으면 선물에 같이 써요.',
    label: '선물에 같이 쓸게요 (옵션, 배송비 등)',
  },
  OWNER_RETURNS: {
    mine: '남으면: 내가 친구들에게 직접 돌려줘요',
    friend: (host) => `남으면 ${host} 님이 직접 돌려줘요.`,
    label: '남은 돈은 내가 친구들에게 직접 돌려줄게요',
  },
}

/** 끝난 뒤 결과에 맞는 한 줄 */
export function ruleResultText(rules: RulesSummary | null | undefined): string {
  if (!rules) return ''
  const applied: AppliedRule | undefined = rules.appliedRule
  if (applied === 'SHORTFALL') return SHORT_TEXT[rules.shortfallRule].mine
  if (applied === 'SURPLUS') return OVER_TEXT[rules.surplusRule].mine
  if (applied === 'EXACT') return '목표 금액을 딱 맞게 채웠어요.'
  return ''
}
