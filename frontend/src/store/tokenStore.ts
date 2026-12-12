import { useSyncExternalStore } from 'react'
import { ownerStore } from './ownerStore'
import { receiverDraft } from './receiverDraft'

/**
 * 주인공 로그인 토큰 저장소. 전역 상태 라이브러리 없이 구독 가능한 작은 저장소로 둠(HL 6.1.2).
 * localStorage 사용(만료 7일은 서버 토큰이 정함). 저장 불가(사생활 보호 모드 등)면 메모리로 대체.
 */
const STORAGE_KEY = 'wishmoa.token'

let memoryToken: string | null = null
const listeners = new Set<() => void>()

function read(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY) ?? memoryToken
  } catch {
    return memoryToken
  }
}

function emit(): void {
  listeners.forEach((listener) => listener())
}

export const tokenStore = {
  get: read,
  set(token: string): void {
    memoryToken = token
    try {
      window.localStorage.setItem(STORAGE_KEY, token)
    } catch {
      // 저장 실패 시 메모리 값만 사용
    }
    emit()
  },
  clear(): void {
    memoryToken = null
    try {
      window.localStorage.removeItem(STORAGE_KEY)
    } catch {
      // 저장소를 쓸 수 없으면 지울 것도 없음
    }
    ownerStore.clear()
    receiverDraft.clear()
    emit()
  },
  subscribe(listener: () => void): () => void {
    listeners.add(listener)
    return () => listeners.delete(listener)
  },
}

export function useIsLoggedIn(): boolean {
  return useSyncExternalStore(tokenStore.subscribe, () => read() !== null)
}
