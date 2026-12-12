/**
 * 주소 판정 단위 시험(명세 verify-fix-spec_20261212 1.2 · 5.2). 실행: npm test (node --test, 타입 지우기 실행)
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { checkTransferLink, usableLink } from '../src/utils/link.ts'

test('usableLink: 비었거나 공백뿐이면 없음', () => {
  assert.equal(usableLink(''), '')
  assert.equal(usableLink('   '), '')
  assert.equal(usableLink(undefined), '')
  assert.equal(usableLink(null), '')
})

test('usableLink: URL 아님 · https 아님이면 없음', () => {
  assert.equal(usableLink('forms'), '')
  assert.equal(usableLink('http://forms.gle/abc'), '')
  assert.equal(usableLink('javascript:alert(1)'), '')
  assert.equal(usableLink('ftp://x/y'), '')
})

test('usableLink: 예약 · 시험용 도메인이면 없음', () => {
  for (const url of [
    'https://example.com/a',
    'https://forms.example.com/owner-survey',
    'https://EXAMPLE.NET/',
    'https://a.b.example.org/x',
    'https://wishmoa.example/terms',
    'https://site.test/',
    'https://x.invalid/',
    'https://app.localhost/',
    'https://localhost/',
    'https://example/',
  ]) {
    assert.equal(usableLink(url), '', url)
  }
})

test('usableLink: 실제 https 주소는 그대로', () => {
  assert.equal(usableLink('https://forms.gle/abc'), 'https://forms.gle/abc')
  assert.equal(usableLink(' https://wishmoa.co.kr/privacy '), 'https://wishmoa.co.kr/privacy')
  // example 이 이름 가운데 들어간 실제 도메인은 막지 않음
  assert.equal(usableLink('https://myexample.com/x'), 'https://myexample.com/x')
})

test('checkTransferLink: 빈 값 · 띄어쓰기 · 형식 오류', () => {
  assert.equal(checkTransferLink(''), 'EMPTY')
  assert.equal(checkTransferLink('  '), 'EMPTY')
  assert.equal(checkTransferLink('abc'), 'INVALID')
  assert.equal(checkTransferLink('http://qr.kakaopay.com/abc'), 'INVALID')
  assert.equal(checkTransferLink('ftp://x/y'), 'INVALID')
  // 붙여 넣은 글의 띄어쓰기 · 줄바꿈은 형식 오류보다 먼저 알림(QA M-3)
  assert.equal(checkTransferLink('https://qr.kakaopay.com/a b'), 'SPACE')
  assert.equal(checkTransferLink('https://qr.kakaopay.com/guar\ndian'), 'SPACE')
  assert.equal(checkTransferLink('카카오페이로 송금받기 https://qr.kakaopay.com/x'), 'SPACE')
})

test('checkTransferLink: 허용 호스트 정확 일치만 OK', () => {
  assert.equal(checkTransferLink('https://qr.kakaopay.com/Ej8abc'), 'OK')
  assert.equal(checkTransferLink(' https://QR.KAKAOPAY.COM/Ej8abc '), 'OK')
  assert.equal(checkTransferLink('https://qr.kakaopay.com.evil.com/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://pay.qr.kakaopay.com/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://kakaopay.com/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://example.com/pay/1'), 'UNSUPPORTED')
})

test('checkTransferLink: 사용자 정보 · 포트 · 빈 포트가 붙으면 거절(서버와 같음)', () => {
  assert.equal(checkTransferLink('https://a@qr.kakaopay.com/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://a:b@qr.kakaopay.com/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://qr.kakaopay.com:8443/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://qr.kakaopay.com:443/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://qr.kakaopay.com:/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://qr.kakaopay.com:abc/x'), 'INVALID')
})

test('checkTransferLink: 역슬래시 · 전각 점 · 아스키 아닌 호스트는 막음(QA M-2)', () => {
  assert.equal(checkTransferLink('https://qr.kakaopay.com\\@evil.example.net/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://qr\uFF0Ekakaopay\uFF0Ecom/x'), 'UNSUPPORTED')
  assert.equal(checkTransferLink('https://qr.kak\u0430opay.com/x'), 'UNSUPPORTED') // 키릴 а
  // 전각 ＠ · ： · ／ 는 서버가 형식 오류로 봄
  assert.equal(checkTransferLink('https://qr.kakaopay.com\uFF20evil.com/x'), 'INVALID')
  assert.equal(checkTransferLink('https://qr.kakaopay.com\uFF1A8443/x'), 'INVALID')
  assert.equal(checkTransferLink('https://qr.kakaopay.com\uFF0Fx'), 'INVALID')
})

test('checkTransferLink: toss.me 는 전용 안내', () => {
  assert.equal(checkTransferLink('https://toss.me/minji'), 'TOSS')
  assert.equal(checkTransferLink('https://TOSS.ME/minji'), 'TOSS')
})

/**
 * 서버 판정 기록: funding/app/domain/receiver_rules.validate_receiver(ownerConfirmed=true)를
 * 2026-12-12 로컬에서 직접 불러 얻은 값. 화면 미리 검사가 같은 코드로 이어져야 함
 */
const SERVER_VERDICTS: [string, 'OK' | 'UNSUPPORTED_LINK_HOST' | 'INVALID_LINK'][] = [
  ["https://qr.kakaopay.com/Ej8abc", 'OK'],
  [" https://QR.KAKAOPAY.COM/Ej8abc ", 'OK'],
  ["HTTPS://qr.kakaopay.com/x", 'OK'],
  ["https://qr.kakaopay.com\\@evil.example.net/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr．kakaopay．com/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com:/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com:8443/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com:443/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com:abc/x", 'INVALID_LINK'],
  ["https://qr.kakaopay.com:99999/x", 'INVALID_LINK'],
  ["https://a@qr.kakaopay.com/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://a:b@qr.kakaopay.com/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com＠evil.com/x", 'INVALID_LINK'],
  ["https://qr.kakaopay.com：8443/x", 'INVALID_LINK'],
  ["https://qr.kakaopay.com.evil.com/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://pay.qr.kakaopay.com/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakаopay.com/x", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com./x", 'UNSUPPORTED_LINK_HOST'],
  ["https://toss.me/minji", 'UNSUPPORTED_LINK_HOST'],
  ["https://qr.kakaopay.com/a b", 'INVALID_LINK'],
  ["https://qr.kakaopay.com/a\tb", 'INVALID_LINK'],
  ["http://qr.kakaopay.com/x", 'INVALID_LINK'],
  ["abc", 'INVALID_LINK'],
  ["https:///x", 'INVALID_LINK'],
  ["https://qr.kakaopay.com", 'OK'],
  ["https://qr.kakaopay.com?x=1", 'OK'],
  ["https://qr.kakaopay.com#f", 'OK'],
  ["https://qr.kakaopay.com/한글", 'OK'],
  ["https://[::1]/x", 'UNSUPPORTED_LINK_HOST'],
  ["ftp://x/y", 'INVALID_LINK'],
  ["https://qr.kakaopay.com／x", 'INVALID_LINK'],
]

test('checkTransferLink: 서버 판정 기록과 같은 결과(31건)', () => {
  const toServer = (c: string) => (c === 'OK' ? 'OK' : c === 'UNSUPPORTED' || c === 'TOSS' ? 'UNSUPPORTED_LINK_HOST' : 'INVALID_LINK')
  for (const [link, verdict] of SERVER_VERDICTS) assert.equal(toServer(checkTransferLink(link)), verdict, JSON.stringify(link))
})
