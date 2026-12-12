/** 서버 오류 응답 공통 형태 - 화면 문구는 `code`로 찾음(문구는 서버 메시지를 그대로 쓰지 않음) */
export interface ApiErrorBody {
  code: string
  message?: string
  details?: unknown
  missingFields?: string[]
}
