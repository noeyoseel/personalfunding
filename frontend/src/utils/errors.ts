import { getErrorCode } from '@/services/api/client'

/** 서버 오류 코드 -> 화면 문구. 서버 메시지는 그대로 쓰지 않음(문구는 이 표가 기준) */
const MESSAGES: Record<string, string> = {
  UNAUTHORIZED: '로그인이 필요해요. 다시 로그인해 주세요.',
  FUNDING_NOT_FOUND: '펀딩을 찾을 수 없어요.',
  FUNDING_UNAVAILABLE: '펀딩을 찾을 수 없어요. 링크를 다시 확인해 주세요.',
  ACTIVE_FUNDING_EXISTS: '이미 진행 중인 펀딩이 있어요.',
  YEARLY_LIMIT: '생일 펀딩은 1년에 1번 열 수 있어요.',
  FUNDING_ALREADY_OPEN: '이미 열린 펀딩이에요. 연 뒤에는 바꿀 수 없어요.',
  FUNDING_CLOSED: '펀딩이 끝났어요.',
  FUNDING_NOT_CLOSED: '아직 끝나지 않은 펀딩이에요.',
  FUNDING_NOT_OPEN: '아직 열리지 않은 펀딩이에요.',
  DEADLINE_PASSED: '마감 시각이 지났어요.',
  CORRECTION_CLOSED: '고칠 수 있는 기간이 지났어요.',
  PARTICIPANT_LIMIT: '참여 인원이 다 찼어요. 마음만으로도 고마워요.',
  EDIT_LIMIT_REACHED: '고칠 수 있는 횟수를 모두 썼어요.',
  EDIT_TOKEN_MISMATCH: '이 휴대폰에서 알린 신고만 고칠 수 있어요.',
  REPORT_NOT_FOUND: '신고를 찾을 수 없어요.',
  VALIDATION_FAILED: '입력한 내용을 다시 확인해 주세요.',
  TARGET_OUT_OF_RANGE: '목표 금액은 5만 원 이상, 100만 원까지 열 수 있어요.',
  GIFT_SOURCE_REQUIRED: '사진이나 쇼핑몰 주소 중 하나는 꼭 넣어 주세요.',
  INVALID_LINK: "링크 모양이 맞지 않아요. 카카오페이 앱의 '송금 링크'를 그대로 붙여 넣어 주세요.",
  UNSUPPORTED_LINK_HOST: '카카오페이 송금 링크만 쓸 수 있어요. 계좌번호로 등록해 주세요.',
  SELF_CHECK_REQUIRED: '직접 열어서 확인해 주세요.',
  INVALID_ACCOUNT: '계좌 정보를 다시 확인해 주세요.',
  BIRTHDAY_PASSED: '다가오는 생일 날짜를 넣어 주세요.',
  BIRTHDAY_TOO_FAR: '생일 30일 전부터 열 수 있어요.',
  DEADLINE_IN_PAST: '마감 시각은 지금보다 뒤로 정해 주세요.',
  DEADLINE_AFTER_BIRTHDAY: '마감은 생일 전에 끝나도록 정해 주세요.',
  MISSING_ITEMS: '비어 있는 내용이 있어요.',
  RULE_ACK_REQUIRED: '고른 기준을 직접 지킨다는 데 체크해 주세요.',
  NICKNAME_REQUIRED: '주인공이 알아볼 별명을 써 주세요.',
  INVALID_AMOUNT: '이 금액은 보탤 수 없어요. 더 작은 금액을 써 주세요.',
  TOO_MANY_REQUESTS: '잠시 뒤에 다시 시도해 주세요.',
  SAVE_FAILED: '저장하지 못했어요. 다시 시도해 주세요.',
}

/** toss.me 링크: 화면 미리 검사 전용 안내(D-12, 문구 verify-sp-3 4.2) */
export const TOSS_LINK_MESSAGE = '토스 송금 링크(toss.me)는 지금 쓸 수 없어요. 토스 계좌번호를 적으면 친구들이 토스로도 보낼 수 있어요.'

/** 붙여 넣은 링크에 띄어쓰기 · 줄바꿈이 섞였을 때(QA M-3). 형식 오류 문구보다 먼저 보임 */
export const LINK_SPACE_MESSAGE = '링크 중간에 띄어쓰기가 들어갔어요. 카카오페이에서 링크만 다시 복사해 붙여 넣어 주세요.'

/** 코드 -> 안내 문구(표에 없으면 빈 문자열) */
export const codeMessage = (code: string): string => MESSAGES[code] ?? ''

export const NETWORK_MESSAGE = '연결이 불안정해요. 잠시 뒤에 다시 시도해 주세요.'

/** 오류 -> 안내 문구. 코드가 표에 없으면 일반 문구 */
export function errorMessage(error: unknown, fallback = '잠시 문제가 생겼어요. 다시 시도해 주세요.'): string {
  const code = getErrorCode(error)
  if (code && MESSAGES[code]) return MESSAGES[code]
  return code ? fallback : NETWORK_MESSAGE
}
