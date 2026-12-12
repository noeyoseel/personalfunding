/**
 * 화면에서 바로 알려 주기 위한 정책 값(즉시 안내용). 최종 판단은 서버 422 `code`가 함.
 * 출처: PRD_20261209 FR-03 · NFR-14, UIUX 7.4 · 7.8. 승인 대기 값은 바뀔 수 있으므로 이 파일 한 곳에서만 정함.
 */
export const POLICY = {
  targetMin: 50_000,
  targetMax: 1_000_000,
  peopleMin: 1,
  peopleMax: 50,
  /** 함께할 친구 수 처음 값(프로토타입 04) */
  peopleDefault: 6,
  /** 생일 30일 전부터 펀딩을 열 수 있음 */
  birthdayWithinDays: 30,
  /** 친구가 한 번에 보탤 수 있는 공통 상한(D2: 한 사람 상한 = 공통 상한) */
  contributionMax: 1_000_000,
  nicknameMax: 10,
  giftNameMax: 40,
} as const

/** 사진을 보내기 전 줄이는 기준(HL 6.1.2: 긴 변 2048px JPEG) */
export const PHOTO = {
  maxSide: 2048,
  quality: 0.85,
  maxBytes: 10 * 1024 * 1024,
} as const

/** 임시 저장 만료(선물 올리기 글자 항목, HL 6.1.2) */
export const DRAFT_TTL_MS = 24 * 60 * 60 * 1000
/** 친구 신고 정보 보관 기간 */
export const REPORT_TTL_MS = 30 * 24 * 60 * 60 * 1000

/**
 * 받을 곳 송금 링크로 쓸 수 있는 호스트(D-12). 서버 funding/app/domain/receiver_rules.py
 * ALLOWED_TRANSFER_LINK_HOSTS 와 같게 유지. 정확히 같은 호스트만 허용(하위 도메인 · 끝 일치 없음)
 */
export const ALLOWED_TRANSFER_LINK_HOSTS = ['qr.kakaopay.com'] as const
