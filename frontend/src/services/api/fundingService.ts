import type {
  AmountCheckRequest,
  AmountCheckResponse,
  BurdenEstimateResponse,
  CorrectionCreateRequest,
  CorrectionResponse,
  DeadlineResponse,
  DeadlineUpdateRequest,
  FundingCreateRequest,
  FundingCreateResponse,
  FundingOpenRequest,
  FundingOpenResponse,
  FundingOwnerResponse,
  FundingReportListResponse,
  GiftResponse,
  GiftUpdateRequest,
  InvitationEventRequest,
  InvitationReceiverResponse,
  InvitationSummaryResponse,
  ManualDepositCreateRequest,
  ManualDepositResponse,
  MyFundingListResponse,
  MyReportResponse,
  ReceiptConfirmationResponse,
  ReceiverSummaryResponse,
  ReceiverUpdateRequest,
  ReportCreateRequest,
  ReportCreateResponse,
  ReportUpdateRequest,
  ReportUpdateResponse,
  RulesUpdateRequest,
  TargetResponse,
  TargetUpdateRequest,
} from '@/types/funding'
import { apiClient } from './client'

const base = '/api/v1'
const idempotency = () => ({ 'Idempotency-Key': crypto.randomUUID() })
const editHeader = (editToken: string) => ({ 'X-Edit-Token': editToken })

/** 주인공용 API (로그인 필요) */
export const fundingService = {
  /** 내 펀딩 기록(D-09). 작성 중 제외, 최근 만든 순 */
  listMyFundings: () => apiClient.get<MyFundingListResponse>(`${base}/fundings`).then((r) => r.data),
  createFunding: (body: FundingCreateRequest) =>
    apiClient.post<FundingCreateResponse>(`${base}/fundings`, body).then((r) => r.data),
  getOwnerFunding: (fundingId: string) =>
    apiClient.get<FundingOwnerResponse>(`${base}/fundings/${fundingId}`).then((r) => r.data),
  updateGift: (fundingId: string, body: GiftUpdateRequest) =>
    apiClient.patch<GiftResponse>(`${base}/fundings/${fundingId}/gift`, body).then((r) => r.data),
  getBurdenEstimate: (fundingId: string, params: { targetAmount: number; friendCount: number }) =>
    apiClient
      .get<BurdenEstimateResponse>(`${base}/fundings/${fundingId}/burden-estimate`, { params })
      .then((r) => r.data),
  updateTarget: (fundingId: string, body: TargetUpdateRequest) =>
    apiClient.patch<TargetResponse>(`${base}/fundings/${fundingId}/target`, body).then((r) => r.data),
  saveReceiver: (fundingId: string, body: ReceiverUpdateRequest) =>
    apiClient.put<ReceiverSummaryResponse>(`${base}/fundings/${fundingId}/receiver`, body).then((r) => r.data),
  updateRules: (fundingId: string, body: RulesUpdateRequest) =>
    apiClient.patch<RulesUpdateRequest>(`${base}/fundings/${fundingId}/rules`, body).then((r) => r.data),
  updateDeadline: (fundingId: string, body: DeadlineUpdateRequest) =>
    apiClient.patch<DeadlineResponse>(`${base}/fundings/${fundingId}/deadline`, body).then((r) => r.data),
  openFunding: (fundingId: string, body: FundingOpenRequest, key: string) =>
    apiClient
      .post<FundingOpenResponse>(`${base}/fundings/${fundingId}/open`, body, { headers: { 'Idempotency-Key': key } })
      .then((r) => r.data),
  listFundingReports: (fundingId: string) =>
    apiClient.get<FundingReportListResponse>(`${base}/fundings/${fundingId}/reports`).then((r) => r.data),
  createReportCorrection: (fundingId: string, reportId: string, body: CorrectionCreateRequest) =>
    apiClient
      .post<CorrectionResponse>(`${base}/fundings/${fundingId}/reports/${reportId}/corrections`, body)
      .then((r) => r.data),
  createManualDeposit: (fundingId: string, body: ManualDepositCreateRequest) =>
    apiClient.post<ManualDepositResponse>(`${base}/fundings/${fundingId}/manual-deposits`, body).then((r) => r.data),
  confirmReceipt: (fundingId: string) =>
    apiClient
      .post<ReceiptConfirmationResponse>(`${base}/fundings/${fundingId}/receipt-confirmation`, undefined, {
        headers: idempotency(),
      })
      .then((r) => r.data),
}

/** 친구용 API (로그인 없음, 초대 토큰으로 접근) */
export const invitationService = {
  getInvitationSummary: (token: string) =>
    apiClient.get<InvitationSummaryResponse>(`${base}/invitations/${token}`).then((r) => r.data),
  checkContributionAmount: (token: string, body: AmountCheckRequest) =>
    apiClient.post<AmountCheckResponse>(`${base}/invitations/${token}/amount-check`, body).then((r) => r.data),
  getInvitationReceiver: (token: string) =>
    apiClient.get<InvitationReceiverResponse>(`${base}/invitations/${token}/receiver`).then((r) => r.data),
  createReport: (token: string, body: ReportCreateRequest) =>
    apiClient.post<ReportCreateResponse>(`${base}/invitations/${token}/reports`, body).then((r) => r.data),
  getMyReport: (token: string, reportId: string, editToken: string) =>
    apiClient
      .get<MyReportResponse>(`${base}/invitations/${token}/reports/${reportId}`, { headers: editHeader(editToken) })
      .then((r) => r.data),
  updateMyReport: (token: string, reportId: string, editToken: string, body: ReportUpdateRequest) =>
    apiClient
      .patch<ReportUpdateResponse>(`${base}/invitations/${token}/reports/${reportId}`, body, {
        headers: editHeader(editToken),
      })
      .then((r) => r.data),
  recordInvitationEvent: (token: string, body: InvitationEventRequest) =>
    apiClient.post<void>(`${base}/invitations/${token}/events`, body).then((r) => r.data),
}
