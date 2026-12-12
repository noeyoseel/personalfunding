/**
 * 카카오톡 공유(피드형) 내용 만들기. 카카오 SDK를 부르지 않는 순수 함수라 단위 시험 가능(tests/kakaoFeed.test.ts)
 * 사진이 없으면 imageUrl 칸을 아예 넣지 않음: 카카오 SDK는 값이 빈(undefined · '') imageUrl을
 * "Illegal argument for imageUrl"로 거절하고, 그러면 공유 창 대신 링크 복사로 넘어감(2026-12-12 실제 키 시험에서 확인)
 */

export interface KakaoFeedLink {
  mobileWebUrl: string
  webUrl: string
}

export interface KakaoFeed {
  objectType: 'feed'
  content: { title: string; description: string; imageUrl?: string; link: KakaoFeedLink }
  buttons: { title: string; link: KakaoFeedLink }[]
}

export interface KakaoFeedInput {
  title: string
  description: string
  url: string
  imageUrl?: string | null
}

/** 카카오가 받는 사진 주소인지: http · https로 시작하는 절대 주소만 */
function usableImageUrl(value: string | null | undefined): string | null {
  const trimmed = value?.trim() ?? ''
  return /^https?:\/\//i.test(trimmed) ? trimmed : null
}

export function buildKakaoFeed(input: KakaoFeedInput): KakaoFeed {
  const link = { mobileWebUrl: input.url, webUrl: input.url }
  const imageUrl = usableImageUrl(input.imageUrl)
  return {
    objectType: 'feed',
    content: {
      title: input.title,
      description: input.description,
      ...(imageUrl ? { imageUrl } : {}),
      link,
    },
    buttons: [{ title: '선물 카드 열기', link }],
  }
}
