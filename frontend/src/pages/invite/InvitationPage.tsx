import { useEffect } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import GiftPhoto from '@/components/common/GiftPhoto'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Logo from '@/components/common/Logo'
import Screen from '@/components/common/Screen'
import SiteLinks from '@/components/common/SiteLinks'
import { useInviteToken } from '@/hooks/useInviteToken'
import { useInvitationSummary } from '@/hooks/useInvitation'
import { getErrorCode, invitationService } from '@/services/api'
import { inviteSession, reportStore } from '@/store'
import { ddayLabel, formatDeadline } from '@/utils/format'
import { OVER_TEXT, SHORT_TEXT } from '@/utils/rules'
import IconGift from '~icons/solar/gift-linear'
import IconOpen from '~icons/solar/arrow-right-up-linear'

/**
 * 친구가 초대 링크로 처음 보는 화면. `/i/:inviteToken` 로 들어오면 토큰을 이 탭에 보관하고
 * 곧바로 `/invite` 로 바꿔 주소창에서 토큰을 숨김(HL 7.2.2.1).
 */
export default function InvitationPage() {
  const { inviteToken } = useParams()
  const navigate = useNavigate()

  useEffect(() => {
    if (!inviteToken) return
    const prev = inviteSession.get()
    // 같은 초대를 다시 열면(송금 앱에서 돌아옴) 진행 상태를 그대로 둠
    if (prev.token !== inviteToken) inviteSession.set({ token: inviteToken, planned: 0, pendingRemit: false, leftForRemit: false, thanks: null })
    navigate('/invite', { replace: true })
  }, [inviteToken, navigate])

  if (inviteToken) return null
  return <InvitationView />
}

function InvitationView() {
  const navigate = useNavigate()
  const token = useInviteToken()
  const session = inviteSession.use()
  const summary = useInvitationSummary(token)
  const mine = token ? reportStore.get(token) : null

  // 송금 앱에 다녀와 같은 링크를 다시 열면 "보냈어요" 화면으로 이어 줌(FR-17)
  useEffect(() => {
    if (session.pendingRemit && !mine) navigate('/invite/report', { replace: true })
  }, [session.pendingRemit, mine, navigate])

  if (!token) return <Navigate to="/invite/status?kind=notfound" replace />
  if (summary.isLoading) return <ScreenSkeleton />
  if (summary.isError || !summary.data) {
    const code = getErrorCode(summary.error)
    if (code === 'FUNDING_UNAVAILABLE' || code === 'FUNDING_NOT_FOUND') return <Navigate to="/invite/status?kind=notfound" replace />
    return <LoadError message="초대를 불러오지 못했어요." onRetry={() => summary.refetch()} />
  }
  const s = summary.data
  if (s.status === 'CLOSED_GOAL') return <Navigate to="/invite/status?kind=full" replace />
  if (s.status === 'CLOSED_DEADLINE') return <Navigate to="/invite/status?kind=closed" replace />

  return (
    <Screen title={`${s.ownerNickname} 님의 생일 선물`}>
      <div className="scroll flex-1 pb-6">
        <div className="flex items-center justify-between px-5 pt-4">
          <Logo height={17} />
          <span className="text-[13px] font-semibold text-accent">{ddayLabel(s.deadlineAt, false)}</span>
        </div>
        <div className="mt-5 px-5">
          <div className="relative grid aspect-[4/3] place-items-center overflow-hidden rounded-xl2 bg-soft">
            {/* 사진 아래에 늘 깔아 둠: 사진이 없거나 불러오는 중이거나 실패해도 아이콘과 안내가 보임 */}
            <div className="text-center" role="img" aria-label="선물 사진이 없어요">
              <IconGift width={44} height={44} className="mx-auto text-rosy" aria-hidden="true" />
              <p className="mt-1 text-[13px] text-ink3">선물 사진이 없어요</p>
            </div>
            <GiftPhoto
              src={s.gift.photoUrl}
              alt={`${s.ownerNickname} 님이 올린 선물 사진: ${s.gift.name}`}
              className="absolute inset-0 h-full w-full bg-soft object-cover"
              fallback={null}
            />
          </div>
          <p className="mt-5 text-[14px] text-ink2">{s.ownerNickname} 님의 생일 선물</p>
          <h1 className="text-[24px] font-bold tracking-tight">{s.gift.name}</h1>
          {s.gift.shopUrl ? (
            <a
              href={s.gift.shopUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-[32px] items-center gap-1 text-[14px] text-ink2 underline decoration-line underline-offset-4"
            >
              쇼핑몰에서 보기
              <IconOpen width={14} height={14} aria-hidden="true" />
              <span className="sr-only">(새 창으로 열림)</span>
            </a>
          ) : null}
          <p className="text-[14px] text-ink2">{formatDeadline(s.deadlineAt)}까지</p>
          <div className="notice mt-5">
            {SHORT_TEXT[s.rules.shortfallRule].friend(s.ownerNickname)} {OVER_TEXT[s.rules.surplusRule].friend(s.ownerNickname)}
          </div>
          <p className="mt-5 text-[15px] text-ink2">못 보태도 괜찮아요.</p>
        </div>
        <SiteLinks
          className="mt-8 border-t border-line px-5 pt-5"
          onAbuseOpen={() => void invitationService.recordInvitationEvent(token, { event: 'ABUSE_CONTACT_OPENED' }).catch(() => undefined)}
        />
      </div>
      <BottomBar narrow>
        {mine ? (
          <div>
            <p className="grid h-[52px] place-items-center rounded-m border border-line bg-white text-[15px] font-semibold text-ink2">
              이미 '보냈어요'를 알렸어요
            </p>
            <p className="mt-2 text-center text-[13px] leading-relaxed text-ink2">
              입금은 {s.ownerNickname} 님이 통장에서 직접 확인해요.
              <br />
              확인 결과는 따로 알려 드리지 않아요.
            </p>
            <Button variant="text" className="mt-1" onClick={() => navigate('/invite/report')}>
              내 신고 고치기
            </Button>
          </div>
        ) : (
          <Button onClick={() => navigate('/invite/amount')}>보태기</Button>
        )}
      </BottomBar>
    </Screen>
  )
}
