import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Screen from '@/components/common/Screen'
import { memberService } from '@/services/api'
import { ownerStore, tokenStore } from '@/store'
import type { NextRoute } from '@/types/member'
import { errorMessage } from '@/utils/errors'
import IconHourglass from '~icons/solar/hourglass-linear'
import { KAKAO_STATE_KEY } from './LoginPage'

const ROUTE: Record<NextRoute, string> = {
  FUNDING_HOME: '/funding',
  CLOSED_CORRECTION: '/funding',
  GIFT_CREATE: '/start',
}

/** 카카오가 돌려보낸 주소: code · state 를 대조하고 로그인 처리. 화면은 "로그인하는 중" 한 가지 */
export default function KakaoCallbackPage() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const [asyncError, setAsyncError] = useState('')
  const started = useRef(false)
  const code = params.get('code')
  const state = params.get('state')
  // 로그인 코드가 없거나 카카오가 오류를 돌려줬는지, 처음 보낸 state와 같은지는 화면을 그릴 때 바로 알 수 있음
  const [expectedState] = useState(() => {
    try {
      return window.sessionStorage.getItem(KAKAO_STATE_KEY)
    } catch {
      return null
    }
  })
  const immediateError =
    params.get('error') || !code
      ? '카카오 로그인을 마치지 못했어요. 동의하지 않으면 시작할 수 없어요.'
      : expectedState && state !== expectedState
        ? '로그인 확인 값이 맞지 않아요. 처음부터 다시 시도해 주세요.'
        : ''
  const error = immediateError || asyncError

  useEffect(() => {
    if (started.current || immediateError || !code) return // 개발 모드 두 번 실행 방지(로그인 코드는 한 번만 쓸 수 있음)
    started.current = true
    try {
      window.sessionStorage.removeItem(KAKAO_STATE_KEY)
    } catch {
      // 지울 것이 없음
    }
    memberService
      .loginWithKakao({ code, redirectUri: `${window.location.origin}/auth/kakao/callback`, state: state ?? undefined })
      .then((res) => {
        tokenStore.set(res.accessToken)
        ownerStore.set({ nickname: res.nickname, fundingId: res.fundingId ?? null })
        navigate(ROUTE[res.nextRoute], { replace: true })
      })
      .catch((e: unknown) => setAsyncError(errorMessage(e, '로그인하지 못했어요. 잠시 뒤에 다시 시도해 주세요.')))
  }, [code, state, immediateError, navigate])

  return (
    <Screen title="로그인하는 중">
      {error ? (
        <>
          <div className="scroll flex flex-1 flex-col justify-center px-6">
            <div className="grid h-16 w-16 place-items-center rounded-full bg-soft">
              <IconHourglass width={30} height={30} className="text-accent" aria-hidden="true" />
            </div>
            <h1 className="mt-6 text-[26px] leading-[1.3] font-bold tracking-tight">로그인하지 못했어요</h1>
            <p className="mt-3 text-[16px] leading-relaxed text-ink2" role="alert">
              {error}
            </p>
          </div>
          <BottomBar>
            <Button variant="line" onClick={() => navigate('/', { replace: true })}>
              처음으로
            </Button>
          </BottomBar>
        </>
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-4 px-6 text-center">
          <span className="spinner text-accent" aria-hidden="true" />
          <h1 className="text-[17px] font-semibold text-ink2">로그인하는 중이에요</h1>
        </div>
      )}
    </Screen>
  )
}
