import { ALLOWED_TRANSFER_LINK_HOSTS } from '../config/policy.ts'

/**
 * 주소 판정(화면 안 빠른 안내용). 이 파일은 다른 모듈 별칭(@/)을 쓰지 않음: node --test 로 바로 시험하기 위함.
 */

/** 예약 · 시험용 도메인(RFC 2606 · 6761). 실제 서비스 주소가 될 수 없음 */
const RESERVED_SUFFIXES = ['.example', '.test', '.invalid', '.localhost'] as const
const RESERVED_DOMAINS = ['example.com', 'example.net', 'example.org'] as const

function parse(url: string): URL | null {
  try {
    return new URL(url)
  } catch {
    return null
  }
}

function isReservedHost(hostname: string): boolean {
  const host = hostname.toLowerCase().replace(/\.$/, '')
  if (host === 'localhost') return true
  if (RESERVED_SUFFIXES.some((s) => host.endsWith(s) || host === s.slice(1))) return true
  return RESERVED_DOMAINS.some((d) => host === d || host.endsWith(`.${d}`))
}

/**
 * 쓸 수 있는 외부 주소면 그대로, 아니면 빈 문자열(= 없음).
 * 비었음 · URL 아님 · https 아님 · 예약 도메인이면 "없음"(명세 1.2). "없음"이면 화면은 글자째 숨김
 */
export function usableLink(url: string | null | undefined): string {
  const value = (url ?? '').trim()
  if (!value) return ''
  const parsed = parse(value)
  if (!parsed || parsed.protocol !== 'https:' || !parsed.hostname) return ''
  if (isReservedHost(parsed.hostname)) return ''
  return value
}

/** 송금 링크 미리 검사 결과. 서버(receiver_rules)가 최종 판단. SPACE = 링크 중간에 띄어쓰기 · 줄바꿈 */
export type TransferLinkCheck = 'EMPTY' | 'SPACE' | 'INVALID' | 'TOSS' | 'UNSUPPORTED' | 'OK'

const LINK_MAX_LENGTH = 2048

/**
 * 서버(Python urllib.parse.urlparse)와 같은 방식으로 주소를 나눔. 브라우저 URL 해석은 `\`를 `/`로,
 * 전각 점(．)을 점으로 바꿔 버려 서버와 판정이 달라지므로 쓰지 않음(QA M-2)
 */
function splitLikeServer(value: string): { scheme: string; netloc: string } | null {
  const colon = value.indexOf(':')
  if (colon <= 0 || !/^[A-Za-z][A-Za-z0-9+.-]*$/.test(value.slice(0, colon))) return null
  const scheme = value.slice(0, colon).toLowerCase()
  const rest = value.slice(colon + 1)
  if (!rest.startsWith('//')) return { scheme, netloc: '' }
  const after = rest.slice(2)
  const end = after.search(/[/?#]/)
  return { scheme, netloc: end === -1 ? after : after.slice(0, end) }
}

/**
 * 아스키 아닌 글자가 정규화(NFKC)되면 구분 글자(/ ? # @ :)가 되는 경우(전각 ＠ · ： 등).
 * 서버(urlsplit의 netloc 검사)는 이런 주소를 형식 오류(INVALID_LINK)로 거절함
 */
function hasDisguisedDelimiter(netloc: string): boolean {
  if ([...netloc].every((ch) => ch.charCodeAt(0) < 0x80)) return false
  const stripped = netloc.replace(/[@:#?]/g, '')
  const normalized = stripped.normalize('NFKC')
  if (normalized === stripped) return false
  return /[/?#@:]/.test(normalized)
}

/**
 * 받을 곳 송금 링크 미리 검사(명세 5.2, 서버 receiver_rules와 같은 기준):
 * 빈칸 · 줄바꿈 → 길이 → https · 호스트 있음 · 포트 숫자(0 ~ 65535) → 허용 호스트 정확 일치(대소문자 무시) · 사용자 정보 · 포트 없음
 */
export function checkTransferLink(raw: string): TransferLinkCheck {
  const value = raw.trim()
  if (!value) return 'EMPTY'
  if (/\s/.test(value)) return 'SPACE'
  if (value.length > LINK_MAX_LENGTH) return 'INVALID'
  const parts = splitLikeServer(value)
  if (!parts || parts.scheme !== 'https') return 'INVALID'
  if (hasDisguisedDelimiter(parts.netloc)) return 'INVALID'
  // 사용자 정보는 마지막 @ 앞(서버 rpartition과 같음)
  const at = parts.netloc.lastIndexOf('@')
  const hasUserInfo = at !== -1
  const hostPort = parts.netloc.slice(at + 1)
  let host = hostPort
  let port: string | null = null
  if (hostPort.startsWith('[')) {
    const close = hostPort.indexOf(']')
    host = close === -1 ? hostPort : hostPort.slice(0, close + 1)
    const tail = close === -1 ? '' : hostPort.slice(close + 1)
    if (tail.startsWith(':')) port = tail.slice(1)
  } else {
    const c = hostPort.indexOf(':')
    if (c !== -1) {
      host = hostPort.slice(0, c)
      port = hostPort.slice(c + 1)
    }
  }
  host = host.replace(/^\[|\]$/g, '').toLowerCase()
  if (!host) return 'INVALID'
  // 빈 포트(`host:`)는 서버가 UNSUPPORTED_LINK_HOST로 봄(2026-12-12 데브-백 변경). 숫자 아님 · 범위 밖은 형식 오류
  if (port !== null && port !== '' && (!/^[0-9]+$/.test(port) || Number(port) > 65535)) return 'INVALID'
  const allowed = (ALLOWED_TRANSFER_LINK_HOSTS as readonly string[]).includes(host)
  if (allowed && !hasUserInfo && port === null) return 'OK'
  if (host === 'toss.me' || host.endsWith('.toss.me')) return 'TOSS'
  return 'UNSUPPORTED'
}
