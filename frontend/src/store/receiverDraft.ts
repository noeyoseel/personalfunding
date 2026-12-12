import type { ReceiverType } from '@/types/funding'
import { createJsonStore } from './createStore'

/**
 * 받을 곳 입력 중 임시 보관(이 탭 안에서만). 송금 앱을 다녀오면 입력한 링크 · 확인 체크가 남아 있게 함.
 * 탭을 닫으면 사라지는 세션 저장소만 쓰고, 저장이 끝나면 바로 지움(NFR-09: 기기에 오래 남기지 않음).
 */
export interface ReceiverDraft {
  type: ReceiverType | null
  link: string
  opened: boolean
  checked: boolean
  bankCode: string
  accountNumber: string
  holderName: string
}

export const EMPTY_RECEIVER_DRAFT: ReceiverDraft = {
  type: null,
  link: '',
  opened: false,
  checked: false,
  bankCode: '',
  accountNumber: '',
  holderName: '',
}

export const receiverDraft = createJsonStore<ReceiverDraft>('session', 'wishmoa.receiver-draft', EMPTY_RECEIVER_DRAFT)
