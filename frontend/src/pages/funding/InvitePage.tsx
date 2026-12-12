import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Choice from '@/components/common/Choice'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Logo from '@/components/common/Logo'
import Screen from '@/components/common/Screen'
import Sheet from '@/components/common/Sheet'
import OwnerMenu from '@/components/owner/OwnerMenu'
import { useInviteMessages } from '@/hooks/useShareContent'
import { useOwnerFunding } from '@/hooks/useOwner'
import { useToast } from '@/hooks/useToast'
import { shareService } from '@/services/api'
import { ownerStore } from '@/store'
import type { ShareChannel } from '@/types/share'
import { copyText, kakaoShareLabel, shareViaKakao } from '@/utils/share'
import IconCheck from '~icons/solar/check-circle-bold'
import IconCopy from '~icons/solar/copy-linear'

const FALLBACK_FIXED_LINE = '못 보태도 괜찮아요.'

export default function InvitePage() {
  const navigate = useNavigate()
  const toast = useToast()
  const owner = useOwnerFunding()
  const messages = useInviteMessages()
  const [picked, setPicked] = useState<string | null>(null)
  const [sheet, setSheet] = useState(false)

  // 내 펀딩 번호가 없으면(저장소가 비었거나 로그아웃) 불러오기 실패가 아니라 내 펀딩 화면으로 안내
  if (!ownerStore.get().fundingId) return <Navigate to="/funding" replace />
  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError || !owner.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  const funding = owner.data
  const nickname = ownerStore.get().nickname
  const giftName = funding.gift?.name ?? '선물'
  const list = messages.data?.messages ?? []
  // 사람이 미리 써 둔 문구 중 하나. 첫 문구가 골라진 채로 시작(말을 고르는 것이라 미리 고름 허용, UIUX 7.10)
  const selected = list.find((m) => m.messageId === picked) ?? list[0]
  const giftLine = `${giftName}, 함께 채워 주세요`
  const subtitle = selected ? `${giftLine} ${selected.text}` : giftLine
  const fixedLine = selected?.fixedLine ?? FALLBACK_FIXED_LINE
  const inviteUrl = funding.inviteUrl ?? ''

  const record = (channel: ShareChannel) =>
    shareService
      .recordShareEvent({
        fundingId: funding.fundingId,
        shareType: selected?.kind ?? 'INVITE',
        channel,
      })
      .catch(() => undefined) // 기록 실패가 공유를 막지 않음

  async function sendKakao() {
    setSheet(false)
    if (!inviteUrl) return
    const result = await shareViaKakao({
      title: `${nickname || '친구'} 님의 생일 선물`,
      description: `${subtitle} ${fixedLine}`,
      url: inviteUrl,
      imageUrl: funding.gift?.photoUrl,
    })
    if (result.ok) {
      void record(result.channel)
      if (result.channel === 'LINK_COPY') toast('링크를 복사했어요. 카카오톡에 붙여 넣어 친한 친구들에게만 보내 주세요.')
    } else {
      toast('보내지 못했어요. 링크 복사를 눌러 보세요.')
    }
  }

  async function copyLink() {
    if (!inviteUrl) return
    if (await copyText(inviteUrl)) {
      toast('링크를 복사했어요. 친한 친구들에게만 보내 주세요.')
      void record('LINK_COPY')
    } else {
      toast('복사하지 못했어요. 주소를 길게 눌러 복사해 주세요.')
    }
  }

  return (
    <Screen title="초대 알리기">
      <div className="scroll flex-1 px-6 pt-8 pb-6">
        <div className="-mt-3 -mr-3 flex items-center justify-between gap-2">
          <p className="flex items-center gap-1.5 text-[14px] font-medium text-accent">
            <IconCheck width={18} height={18} aria-hidden="true" />
            펀딩을 열었어요
          </p>
          <OwnerMenu />
        </div>
        <h1 className="title mt-2">
          이제 단톡방에
          <br />
          링크를 보내 볼까요?
        </h1>

        <div className="mt-8 rounded-xl2 bg-[#F3E9E5] p-5">
          <p className="mb-2 text-[12px] text-ink3">단톡방에 이렇게 보여요</p>
          <div className="rounded-l border border-line bg-white p-4">
            <Logo height={13} alt="" />
            <p className="mt-3 text-[17px] font-bold tracking-tight">{nickname ? `${nickname} 님의 생일 선물` : '생일 선물'}</p>
            <p className="text-[14px] text-ink2">{giftLine}</p>
            {selected ? <p className="mt-1 text-[14px] text-ink2">{selected.text}</p> : null}
            <p className="mt-1 text-[13px] text-ink3">{fixedLine}</p>
            <p className="mt-3 grid h-10 place-items-center rounded-m bg-soft text-[14px] font-semibold" aria-hidden="true">
              선물 카드 열기
            </p>
          </div>
        </div>
        {list.length > 1 ? (
          <div className="mt-8">
            <p className="text-[15px] font-bold">어떻게 알릴까요?</p>
            <div className="mt-3 space-y-2" role="radiogroup" aria-label="알림 문구">
              {list.map((m) => (
                <Choice key={m.messageId} checked={selected?.messageId === m.messageId} onSelect={() => setPicked(m.messageId)}>
                  {m.text}
                </Choice>
              ))}
            </div>
          </div>
        ) : null}
      </div>
      <BottomBar className="space-y-2">
        <Button variant="kakao" disabled={!inviteUrl} onClick={() => setSheet(true)}>
          {kakaoShareLabel()}
        </Button>
        <Button variant="line" disabled={!inviteUrl} onClick={copyLink}>
          <IconCopy width={18} height={18} aria-hidden="true" />
          링크 복사
        </Button>
        <Button variant="text" onClick={() => navigate('/funding')}>
          내 펀딩 보기
        </Button>
      </BottomBar>

      <Sheet open={sheet} title="친한 친구들에게만 보내 주세요" onClose={() => setSheet(false)}>
        <ul className="mt-4 list-disc space-y-2 pl-5 text-[15px] leading-relaxed text-ink2">
          <li>링크를 받은 사람은 누구나 선물을 볼 수 있어요.</li>
          <li>공유 카드에는 금액과 받을 곳이 들어가지 않아요.</li>
          <li>못 보태도 괜찮다는 말이 함께 보여요.</li>
        </ul>
        <div className="mt-6 space-y-2">
          <Button variant="kakao" onClick={() => void sendKakao()}>
            알겠어요, 보내기
          </Button>
          <Button variant="text" onClick={() => setSheet(false)}>
            취소
          </Button>
        </div>
      </Sheet>
    </Screen>
  )
}
