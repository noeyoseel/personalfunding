/**
 * 카카오톡 공유 내용 단위 시험. 실행: npm test (node --test, 타입 지우기 실행)
 * 배경: 사진 없는 펀딩에서 imageUrl: undefined를 넘기면 카카오 SDK 2.8.5가 거절해 링크 복사로 넘어갔음(2026-12-12)
 */
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { buildKakaoFeed } from '../src/utils/kakaoFeed.ts'

const base = { title: '이소연 님의 생일 선물', description: '함께 채워 주세요', url: 'https://wishmoa.example/i/abc' }

test('buildKakaoFeed: 사진이 없으면 imageUrl 칸 자체가 없음', () => {
  for (const imageUrl of [undefined, null, '', '   ']) {
    const feed = buildKakaoFeed({ ...base, imageUrl })
    assert.equal('imageUrl' in feed.content, false, `imageUrl=${String(imageUrl)}`)
  }
})

test('buildKakaoFeed: http · https 절대 주소 사진만 넣음', () => {
  assert.equal(buildKakaoFeed({ ...base, imageUrl: 'https://cdn.example/p.jpg' }).content.imageUrl, 'https://cdn.example/p.jpg')
  assert.equal(buildKakaoFeed({ ...base, imageUrl: ' http://localhost:4566/p.jpg ' }).content.imageUrl, 'http://localhost:4566/p.jpg')
  assert.equal('imageUrl' in buildKakaoFeed({ ...base, imageUrl: '/images/p.jpg' }).content, false)
  assert.equal('imageUrl' in buildKakaoFeed({ ...base, imageUrl: 'data:image/png;base64,xx' }).content, false)
})

test('buildKakaoFeed: 링크 · 단추는 초대 주소 하나로 같음', () => {
  const feed = buildKakaoFeed(base)
  assert.equal(feed.objectType, 'feed')
  assert.deepEqual(feed.content.link, { mobileWebUrl: base.url, webUrl: base.url })
  assert.deepEqual(feed.buttons, [{ title: '선물 카드 열기', link: { mobileWebUrl: base.url, webUrl: base.url } }])
  assert.equal(feed.content.title, base.title)
  assert.equal(feed.content.description, base.description)
})
