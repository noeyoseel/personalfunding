import { Navigate } from 'react-router-dom'
import Button from '@/components/common/Button'
import Logo from '@/components/common/Logo'
import Screen from '@/components/common/Screen'
import { LINKS, usableLink } from '@/config/links'
import { useToast } from '@/hooks/useToast'
import { ownerStore, useIsLoggedIn } from '@/store'
import { loadKakao } from '@/utils/share'
import IconGift from '~icons/solar/gift-linear'

export const KAKAO_STATE_KEY = 'wishmoa.kakao-state'

function KakaoMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#191919"
        d="M12 3C6.48 3 2 6.58 2 11c0 2.83 1.84 5.3 4.6 6.72l-.94 3.44c-.08.3.26.54.52.37l4.1-2.7c.56.07 1.13.11 1.72.11 5.52 0 10-3.58 10-8S17.52 3 12 3z"
      />
    </svg>
  )
}

/** 동의 안내 속 이름: 쓸 수 있는 주소가 있으면 밑줄 링크(새 창), 없으면 보통 글자(D-11, 명세 4.3) */
function PolicyName({ url, children }: { url: string; children: string }) {
  const href = usableLink(url)
  if (!href) return <strong className="font-semibold">{children}</strong>
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="font-semibold underline underline-offset-2">
      {children}
      <span className="sr-only">(새 창으로 열림)</span>
    </a>
  )
}

export default function LoginPage() {
  const toast = useToast()
  const loggedIn = useIsLoggedIn()

  // 이미 로그인했으면 진행 중 펀딩이 있을 때 내 펀딩으로(FR-01)
  if (loggedIn) return <Navigate to={ownerStore.get().fundingId ? '/funding' : '/start'} replace />

  async function start() {
    const state = crypto.randomUUID()
    try {
      window.sessionStorage.setItem(KAKAO_STATE_KEY, state)
    } catch {
      // 저장 못 하면 state 대조 없이 진행(서버가 코드를 검증함)
    }
    const redirectUri = `${window.location.origin}/auth/kakao/callback`
    // 로컬 개발: 카카오 대역의 인가 주소로 이동(대역이 code · state를 붙여 되돌려 보냄)
    const authorizeUrl = import.meta.env.VITE_KAKAO_AUTHORIZE_URL
    if (authorizeUrl) {
      const query = new URLSearchParams({ redirect_uri: redirectUri, state })
      const stubMember = import.meta.env.VITE_KAKAO_STUB_MEMBER
      if (stubMember) query.set('member', stubMember)
      window.location.assign(`${authorizeUrl}?${query.toString()}`)
      return
    }
    const kakao = await loadKakao()
    if (kakao) {
      kakao.Auth.authorize({ redirectUri, state })
      return
    }
    toast('카카오 로그인 준비 중이에요. 잠시 뒤에 다시 시도해 주세요.')
  }

  return (
    <Screen title="로그인" className="mesh">
      <div className="flex flex-1 flex-col justify-center px-6">
        <Logo height={32} className="self-start" />
        <h1 className="mt-10 text-[34px] leading-[1.2] font-bold tracking-tight">
          마음을 모아,
          <br />
          원하는 선물로<span className="font-en text-rosy">.</span>
        </h1>
        <p className="mt-4 text-[16px] text-ink2">친구들과 함께 만드는 나만의 생일 선물.</p>
        <div className="relative mt-12 h-[120px]" aria-hidden="true">
          <div className="float glass absolute top-0 left-0 flex items-center gap-3 rounded-l px-4 py-3">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-soft">
              <IconGift width={18} height={18} className="text-accent" />
            </span>
            <p className="text-[14px] leading-tight font-semibold">
              갖고 싶은 선물 하나를
              <br />
              친구들과 함께 채워요
            </p>
          </div>
        </div>
      </div>
      <div className="space-y-3 px-6 pb-[max(2rem,env(safe-area-inset-bottom))]">
        <Button variant="kakao" onClick={start}>
          <KakaoMark />
          카카오로 시작하기
        </Button>
        <p className="text-center text-[12px] leading-relaxed text-ink3">
          시작하면 <PolicyName url={LINKS.terms}>이용약관</PolicyName>과{' '}
          <PolicyName url={LINKS.privacyPolicy}>개인정보 처리방침</PolicyName>에 동의하게 돼요.
        </p>
      </div>
    </Screen>
  )
}
