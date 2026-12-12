/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_KAKAO_JS_KEY?: string
  /** 카카오 JavaScript SDK 주소 · 무결성 해시(HL 6.1.2: 지연 로드 + 해시 고정) */
  readonly VITE_KAKAO_SDK_URL?: string
  readonly VITE_KAKAO_SDK_INTEGRITY?: string
  /** 카카오 로그인 시작 주소를 직접 지정(로컬 개발: 카카오 대역 /oauth/authorize). 비우면 카카오 SDK가 진짜 카카오로 보냄 */
  readonly VITE_KAKAO_AUTHORIZE_URL?: string
  /** 대역 로그인 때 고를 카카오 회원 번호(비우면 대역 기본 회원) */
  readonly VITE_KAKAO_STUB_MEMBER?: string
  readonly VITE_ABUSE_CONTACT_URL?: string
  readonly VITE_PRIVACY_POLICY_URL?: string
  /** 이용약관 주소(D-11, 로그인 동의 한 줄 · 메뉴) */
  readonly VITE_TERMS_URL?: string
  /** 주인공 사후 설문 주소(D-10, 마무리 화면). 비면 버튼을 숨김 */
  readonly VITE_OWNER_SURVEY_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
