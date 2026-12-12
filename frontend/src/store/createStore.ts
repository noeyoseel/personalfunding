import { useSyncExternalStore } from 'react'

/**
 * 작은 저장소 만들기. 전역 상태 라이브러리 없이 구독 가능한 값 하나를 들고 있음(HL 6.1.2).
 * 브라우저 저장소를 쓸 수 없으면(사생활 보호 모드 등) 메모리 값으로 대신함.
 */
export interface JsonStore<T> {
  get: () => T
  set: (next: T) => void
  update: (patch: Partial<T>) => void
  clear: () => void
  subscribe: (listener: () => void) => () => void
  use: () => T
}

type Kind = 'local' | 'session'

export function createJsonStore<T extends object>(kind: Kind, key: string, empty: T): JsonStore<T> {
  let memory: T = empty
  let cache: { raw: string | null; value: T } | null = null
  const listeners = new Set<() => void>()

  const storage = (): Storage | null => {
    try {
      return kind === 'local' ? window.localStorage : window.sessionStorage
    } catch {
      return null
    }
  }

  function get(): T {
    const raw = storage()?.getItem(key) ?? null
    if (raw === null) return memory
    if (cache && cache.raw === raw) return cache.value
    try {
      const value = { ...empty, ...(JSON.parse(raw) as T) }
      cache = { raw, value }
      return value
    } catch {
      return memory
    }
  }

  const emit = () => listeners.forEach((l) => l())
  const subscribe = (listener: () => void): (() => void) => {
    listeners.add(listener)
    return () => listeners.delete(listener)
  }

  function set(next: T): void {
    memory = next
    try {
      storage()?.setItem(key, JSON.stringify(next))
    } catch {
      // 저장 실패 시 메모리 값만 사용
    }
    emit()
  }

  return {
    get,
    set,
    update: (patch) => set({ ...get(), ...patch }),
    clear() {
      memory = empty
      cache = null
      try {
        storage()?.removeItem(key)
      } catch {
        // 지울 것이 없음
      }
      emit()
    },
    subscribe,
    use: () => useSyncExternalStore(subscribe, get),
  }
}
