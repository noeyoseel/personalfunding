/** funding-api.yaml 스키마(친구용에는 금액 필드가 없음: ADR-017) */
export type FundingStatus = 'DRAFT' | 'OPEN' | 'CLOSED_GOAL' | 'CLOSED_DEADLINE' | 'PAUSED' | 'PURGED'
export type InvitationStatus = 'OPEN' | 'CLOSED_GOAL' | 'CLOSED_DEADLINE'
export type FundingItem = 'GIFT' | 'TARGET' | 'RECEIVER' | 'RULES' | 'DEADLINE'
export type ShortfallRule = 'OWNER_COVERS' | 'SWITCH_GIFT'
export type SurplusRule = 'SPEND_ON_GIFT' | 'OWNER_RETURNS'
export type AppliedRule = 'SHORTFALL' | 'SURPLUS' | 'EXACT'
export type FundingGrade = 'NORMAL' | 'HIGH' | 'PREMIUM'
export type ReceiverType = 'TRANSFER_LINK' | 'BANK_ACCOUNT'
export type ReportKind = 'FRIEND' | 'OWNER_SHARE' | 'MANUAL'
export type ReportStatus = 'ACTIVE' | 'UNCONFIRMED'

export interface RulesSummary {
  shortfallRule: ShortfallRule
  surplusRule: SurplusRule
  appliedRule?: AppliedRule
}

export interface FundingCreateRequest {
  occasion: 'BIRTHDAY'
  ownerNickname: string
}
export interface FundingCreateResponse {
  fundingId: string
  status: FundingStatus
}

export interface GiftUpdateRequest {
  name: string
  price: number
  shopUrl?: string | null
  photoKey?: string | null
}
export interface GiftResponse {
  name: string
  price: number
  shopUrl?: string | null
  photoKey?: string | null
  photoUrl?: string | null
  defaultTargetAmount: number
}

export interface BurdenEstimateResponse {
  targetAmount: number
  friendCount: number
  perPersonAmountRaw: number
  perPersonAmount: number
  guideCode?: 'OVER_USUAL_GIFT'
}

export interface TargetUpdateRequest {
  targetAmount: number
  expectedFriendCount?: number | null
}
export interface TargetResponse {
  targetAmount: number
  expectedFriendCount?: number | null
  minAmount: number
  maxAmount: number
}

export interface ReceiverUpdateRequest {
  type: ReceiverType
  transferLink?: string | null
  ownerConfirmed?: boolean | null
  bankCode?: string | null
  accountNumber?: string | null
  holderName?: string | null
}
export interface ReceiverSummaryResponse {
  type: ReceiverType
  maskedValue: string
}

export interface RulesUpdateRequest {
  shortfallRule: ShortfallRule
  surplusRule: SurplusRule
}

export interface DeadlineUpdateRequest {
  birthday: string
  deadlineAt: string
}
export interface DeadlineResponse {
  birthday: string
  deadlineAt: string
}

export interface FundingOpenRequest {
  ruleAcknowledged: boolean
}
export interface FundingOpenResponse {
  fundingId: string
  status: FundingStatus
  inviteToken: string
  inviteUrl: string
  grade: FundingGrade
  openedAt: string
}

export interface OwnerGift {
  name?: string
  price?: number
  shopUrl?: string | null
  photoKey?: string | null
  photoUrl?: string | null
}

export interface FundingOwnerResponse {
  fundingId: string
  status: FundingStatus
  gift?: OwnerGift | null
  targetAmount?: number | null
  expectedFriendCount?: number | null
  perPersonAmount?: number | null
  totalReported: number
  progressPercent: number
  ownerContribution?: number | null
  cheerCount: number
  cheererNicknames: string[]
  rules?: RulesSummary | null
  birthday?: string | null
  deadlineAt?: string | null
  grade?: FundingGrade | null
  inviteUrl?: string | null
  receiver?: ReceiverSummaryResponse | null
  missingItems?: FundingItem[]
  closedAt?: string | null
  correctionUntil?: string | null
  correctable: boolean
  receiptConfirmedAt?: string | null
}

export interface ReportItem {
  reportId: string
  nickname: string
  amount: number
  originalAmount?: number | null
  kind: ReportKind
  status: ReportStatus
  reportedAt: string
  correctedAt?: string | null
}
export interface FundingReportListResponse {
  items: ReportItem[]
  totalReported: number
  targetAmount: number
  progressPercent: number
  unconfirmedCount: number
  correctable: boolean
  correctionUntil?: string | null
  rules: RulesSummary
}

export interface CorrectionCreateRequest {
  type: 'AMOUNT_FIX' | 'UNCONFIRMED' | 'RESTORE'
  amount?: number | null
}
export interface CorrectionResponse {
  report: ReportItem
  totalReported: number
  progressPercent: number
  rules: RulesSummary
}

export interface ManualDepositCreateRequest {
  nickname: string
  amount: number
}
export interface ManualDepositResponse {
  reportId: string
  kind: ReportKind
  totalReported: number
  progressPercent: number
  rules: RulesSummary
}

export interface ReceiptConfirmationResponse {
  receiptConfirmedAt: string
  receiverDeleted: boolean
  rules: RulesSummary
  surveyLinkCode?: string | null
}

/* ---- 친구용(초대 링크) ---- */
export interface InvitationGift {
  name: string
  photoUrl?: string | null
  shopUrl?: string | null
}
export interface InvitationSummaryResponse {
  status: InvitationStatus
  ownerNickname: string
  gift: InvitationGift
  cheerCount: number
  rules: RulesSummary
  deadlineAt: string
  recommendedAmounts: number[]
}

export type AmountMethod = 'RECOMMENDED_1' | 'RECOMMENDED_2' | 'RECOMMENDED_3' | 'CUSTOM'
export interface AmountCheckRequest {
  amount: number
  method: AmountMethod
}
export interface AmountCheckResponse {
  needsConfirm: boolean
}

export interface InvitationReceiverResponse {
  type: ReceiverType
  transferLink?: string | null
  bankCode?: string | null
  bankName?: string | null
  accountNumber?: string | null
  holderName?: string | null
  holderNameNoticeCode?: 'OWNER_ENTERED_NAME'
  guideCode?: 'CHECK_BEFORE_TRANSFER'
}

export interface ReportCreateRequest {
  reportId: string
  nickname: string
  amount: number
}
export interface ReportCreateResponse {
  reportId: string
  editToken: string
  cheerCount: number
  closed: boolean
}
export interface MyReportResponse {
  reportId: string
  nickname: string
  amount: number
  editable: boolean
}
export interface ReportUpdateRequest {
  nickname: string
  amount: number
}
export interface ReportUpdateResponse {
  reportId: string
  closed: boolean
}
export interface InvitationEventRequest {
  event: 'ABUSE_CONTACT_OPENED'
}

/** 내 펀딩 기록 카드 1장(D-09, GET /api/v1/fundings). 금액 · 받을 곳 · 초대 주소 없음 */
export interface MyFundingItem {
  fundingId: string
  status: Exclude<FundingStatus, 'DRAFT' | 'PURGED'>
  giftName: string | null
  deadlineAt: string | null
  closedAt: string | null
  receiptConfirmedAt: string | null
}

export interface MyFundingListResponse {
  items: MyFundingItem[]
}
