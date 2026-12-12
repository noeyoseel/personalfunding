import { getRuntimeConfig } from '@/config/runtime'
import type { ShareChannel } from '@/types/share'
import { buildKakaoFeed, type KakaoFeed } from '@/utils/kakaoFeed'

interface KakaoSdk {
  isInitialized: () => boolean
  init: (key: string) => void
  Auth: { authorize: (opts: { redirectUri: string; state?: string }) => void }
  Share: {
    sendDefault: (opts: KakaoFeed) => void
  }
}

declare global {
  interface Window {
    Kakao?: KakaoSdk
  }
}

/** SDK 주소 · 무결성 해시는 빌드 환경변수(HL 6.1.2: 로그인 · 공유 화면에서만 지연 로드 + 해시 고정) */
const SDK_URL = import.meta.env.VITE_KAKAO_SDK_URL ?? ''
const SDK_INTEGRITY = import.meta.env.VITE_KAKAO_SDK_INTEGRITY ?? ''

const SDK_LOAD_TIMEOUT_MS = 5000

let loading: Promise<KakaoSdk | null> | null = null

/** 카카오 SDK를 필요할 때 한 번만 불러옴. 키나 주소가 없으면 null(공유는 링크 복사로 대신함) */
export function loadKakao(): Promise<KakaoSdk | null> {
  const key = getRuntimeConfig().KAKAO_JS_KEY
  if (!key || !SDK_URL) return Promise.resolve(null)
  if (window.Kakao) {
    if (!window.Kakao.isInitialized()) window.Kakao.init(key)
    return Promise.resolve(window.Kakao)
  }
  loading ??= new Promise<KakaoSdk | null>((resolve) => {
    // 일정 시간 안에 준비되지 않으면 기다리지 않고 링크 복사로 넘어감
    const timer = window.setTimeout(() => {
      loading = null
      resolve(null)
    }, SDK_LOAD_TIMEOUT_MS)
    const script = document.createElement('script')
    script.src = SDK_URL
    if (SDK_INTEGRITY) {
      script.integrity = SDK_INTEGRITY
      script.crossOrigin = 'anonymous'
    }
    script.async = true
    script.onload = () => {
      window.clearTimeout(timer)
      if (window.Kakao && !window.Kakao.isInitialized()) window.Kakao.init(key)
      resolve(window.Kakao ?? null)
    }
    script.onerror = () => {
      window.clearTimeout(timer)
      loading = null
      resolve(null)
    }
    document.head.appendChild(script)
  })
  return loading
}

/** 카카오 공유를 쓸 수 있게 설정돼 있는지(런타임 키와 SDK 주소가 있을 때) */
export function isKakaoConfigured(): boolean {
  return Boolean(getRuntimeConfig().KAKAO_JS_KEY && SDK_URL)
}

/** 손가락으로 쓰는 기기에서만 휴대폰 기본 공유 창을 씀(PC 브라우저는 창이 열리지 않은 채 멈출 수 있음) */
function canNativeShare(): boolean {
  return typeof navigator.share === 'function' && window.matchMedia('(pointer: coarse)').matches
}

/** 보내기 단추 이름: 카카오 공유를 쓸 수 있을 때만 카카오 공유 이름, 아니면 실제 동작(링크 받기)에 맞춤 */
export function kakaoShareLabel(target: 'kakao' | 'chat' = 'kakao'): string {
  const where = target === 'kakao' ? '카카오톡으로 보내기' : '단톡방에 보내기'
  if (isKakaoConfigured()) return where
  // 키 없을 때 이름(담당자 결정 2026-12-12, verify-sp-4 4장 #3): 하는 일 그대로 "링크 복사해서 …"
  return canNativeShare() ? '공유하기' : target === 'kakao' ? '링크 복사해서 카톡에 보내기' : '링크 복사해서 단톡방에 보내기'
}

export interface SharePayload {
  title: string
  description: string
  url: string
  imageUrl?: string | null
}

export type ShareResult = { channel: ShareChannel; ok: true } | { channel: null; ok: false }

/** 링크 복사. 실패하면 false */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}

/** 카카오톡 보내기: SDK가 있으면 카카오 공유 창, 없으면 휴대폰 기본 공유 창, 그것도 없으면 링크 복사 */
export async function shareViaKakao(payload: SharePayload): Promise<ShareResult> {
  const kakao = await loadKakao()
  if (kakao) {
    try {
      // 사진이 없으면 imageUrl 칸을 빼고 보냄(빈 값은 카카오가 거절함, kakaoFeed.ts 참고)
      kakao.Share.sendDefault(buildKakaoFeed(payload))
      return { channel: 'KAKAO', ok: true }
    } catch {
      // 공유 창을 못 열면 아래 링크 복사로 넘어감
    }
  }
  if (canNativeShare()) {
    try {
      await navigator.share({ title: payload.title, text: payload.description, url: payload.url })
      return { channel: 'NATIVE_SHARE', ok: true }
    } catch {
      return { channel: null, ok: false }
    }
  }
  return (await copyText(payload.url)) ? { channel: 'LINK_COPY', ok: true } : { channel: null, ok: false }
}
