import { Navigate, useNavigate } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Screen from '@/components/common/Screen'
import { useInviteToken } from '@/hooks/useInviteToken'
import { useInvitationSummary } from '@/hooks/useInvitation'
import { inviteSession } from '@/store'
import IconBell from '~icons/solar/bell-linear'
import IconHandHeart from '~icons/solar/hand-heart-linear'

export default function ThankYouPage() {
  const navigate = useNavigate()
  const token = useInviteToken()
  const summary = useInvitationSummary(token)
  const thanks = inviteSession.use().thanks

  if (!token || !thanks) return <Navigate to="/invite" replace />
  const host = summary.data?.ownerNickname ?? '주인공'

  return (
    <Screen title="고마워요" className="mesh">
      <div className="flex flex-1 flex-col justify-center px-6">
        <div className="grid h-16 w-16 place-items-center rounded-full border border-line bg-white">
          <IconHandHeart width={30} height={30} className="text-accent" aria-hidden="true" />
        </div>
        <h1 className="mt-6 text-[30px] leading-[1.25] font-bold tracking-tight">{thanks.closed ? '목표를 다 채웠어요!' : '고마워요!'}</h1>
        <p className="mt-3 text-[16px] leading-relaxed text-ink2">
          {host} 님에게 {thanks.nickname} 님이 보냈다고 알렸어요. 금액은 다른 친구에게 보이지 않아요.
        </p>
        <p className="mt-2 text-[14px] leading-relaxed text-ink3">
          {host} 님 통장에는 보낸 사람 이름과 금액이 찍혀요. 입금 확인은 {host} 님이 통장에서 직접 해요.
        </p>
        <p className="mt-5 inline-flex h-7 items-center gap-1.5 self-start rounded-full border border-peach bg-white px-3 text-[13px] font-semibold text-accent">
          <IconBell width={15} height={15} aria-hidden="true" />
          '보냈어요' 알림 보냄 · 입금 확인 전
        </p>
      </div>
      <BottomBar>
        <Button variant="line" onClick={() => navigate('/invite')}>
          펀딩 화면으로
        </Button>
      </BottomBar>
    </Screen>
  )
}
