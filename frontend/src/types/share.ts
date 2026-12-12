/** share-api.yaml 스키마 */
export interface InviteMessage {
  messageId: string
  kind: 'INVITE' | 'INVITE_DELEGATE'
  text: string
  fixedLine: string
}
export interface InviteMessageListResponse {
  occasion: 'BIRTHDAY'
  messages: InviteMessage[]
}
export interface ClosingCardPhrase {
  phraseId: string
  text: string
}
export interface ClosingCardPhraseListResponse {
  phrases: ClosingCardPhrase[]
}
export type ShareType = 'INVITE' | 'INVITE_DELEGATE' | 'CLOSING_CARD'
export type ShareChannel = 'KAKAO' | 'SMS' | 'LINK_COPY' | 'NATIVE_SHARE'
export interface ShareEventRequest {
  fundingId: string
  shareType: ShareType
  channel: ShareChannel
}
export interface PhotoUploadResponse {
  photoKey: string
  url: string
  width: number
  height: number
}
export interface ClosingCardSaveRequest {
  phraseId: string
  photoKey?: string | null
}
export interface ClosingCardResponse {
  phrase: string
  extraLine?: string | null
  photoUrl?: string | null
  surveyUrl: string
}
