import type {
  ClosingCardPhraseListResponse,
  ClosingCardResponse,
  ClosingCardSaveRequest,
  InviteMessageListResponse,
  PhotoUploadResponse,
  ShareEventRequest,
} from '@/types/share'
import { apiClient } from './client'

const base = '/api/v1/share'

export const shareService = {
  listInviteMessages: () =>
    apiClient
      .get<InviteMessageListResponse>(`${base}/invite-messages`, { params: { occasion: 'BIRTHDAY' } })
      .then((r) => r.data),
  listClosingCardPhrases: () =>
    apiClient.get<ClosingCardPhraseListResponse>(`${base}/closing-card-phrases`).then((r) => r.data),
  recordShareEvent: (body: ShareEventRequest) => apiClient.post<void>(`${base}/events`, body).then((r) => r.data),
  uploadPhoto: (file: Blob, purpose: 'GIFT' | 'PURCHASE' = 'GIFT') => {
    const form = new FormData()
    form.append('file', file, 'photo.jpg')
    form.append('purpose', purpose)
    // multipart는 브라우저가 경계값(boundary)을 붙이도록 Content-Type을 비움
    return apiClient
      .post<PhotoUploadResponse>(`${base}/photos`, form, { headers: { 'Content-Type': undefined }, timeout: 30_000 })
      .then((r) => r.data)
  },
  saveClosingCard: (fundingId: string, body: ClosingCardSaveRequest) =>
    apiClient.put<ClosingCardResponse>(`${base}/fundings/${fundingId}/closing-card`, body).then((r) => r.data),
  getClosingCardByInvitation: (token: string) =>
    apiClient.get<ClosingCardResponse>(`${base}/invitations/${token}/closing-card`).then((r) => r.data),
}
