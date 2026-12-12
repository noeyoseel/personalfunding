import { usableLink } from '@/utils/link'

/**
 * 문의 · 처리방침 · 약관 · 주인공 설문 주소(D-07 · D-10 · D-11). 빌드 시점 환경변수로 받음.
 * 화면은 반드시 usableLink()를 거쳐 씀: 빈 값 · https 아님 · 예약 도메인이면 "없음"이고 글자째 숨김(명세 1.2)
 */
export const LINKS = {
  abuseContact: import.meta.env.VITE_ABUSE_CONTACT_URL ?? '',
  privacyPolicy: import.meta.env.VITE_PRIVACY_POLICY_URL ?? '',
  terms: import.meta.env.VITE_TERMS_URL ?? '',
  ownerSurvey: import.meta.env.VITE_OWNER_SURVEY_URL ?? '',
} as const

export { usableLink }
