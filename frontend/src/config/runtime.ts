/**
 * 런타임 환경변수 읽기.
 * 값은 public/runtime-env.js(tools/generate-runtime-env.sh가 .env에서 생성)가 window에 넣고,
 * 없으면 빌드 시점 VITE_* 값으로 대신함. 값이 없으면 빈 문자열(같은 주소로 요청).
 */
export interface RuntimeConfig {
  APP_ENV: string
  API_BASE_URL: string
  KAKAO_JS_KEY: string
}

declare global {
  interface Window {
    __runtime_config__?: Partial<RuntimeConfig>
  }
}

export function getRuntimeConfig(): RuntimeConfig {
  const injected = window.__runtime_config__ ?? {}
  return {
    APP_ENV: injected.APP_ENV || import.meta.env.MODE,
    API_BASE_URL: injected.API_BASE_URL || import.meta.env.VITE_API_BASE_URL || '',
    KAKAO_JS_KEY: injected.KAKAO_JS_KEY || import.meta.env.VITE_KAKAO_JS_KEY || '',
  }
}
