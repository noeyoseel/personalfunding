import { Navigate } from 'react-router-dom'
import { useState } from 'react'
import AppBar from '@/components/common/AppBar'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Choice from '@/components/common/Choice'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Logo from '@/components/common/Logo'
import Screen from '@/components/common/Screen'
import OwnerMenu from '@/components/owner/OwnerMenu'
import { useOwnerFunding } from '@/hooks/useOwner'
import { useClosingPhrases } from '@/hooks/useShareContent'
import { useToast } from '@/hooks/useToast'
import { shareService } from '@/services/api'
import { cardChoice, ownerStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { copyText, kakaoShareLabel, shareViaKakao } from '@/utils/share'

export default function ThanksCardPage() {
  const toast = useToast()
  const owner = useOwnerFunding()
  const phrases = useClosingPhrases()
  const [picked, setPicked] = useState<string | null>(() => {
    const id = ownerStore.get().fundingId
    return id ? cardChoice.get(id) : null
  })
  const [sending, setSending] = useState(false)

  if (!ownerStore.get().fundingId) return <Navigate to="/funding" replace />
  if (owner.isLoading || phrases.isLoading) return <ScreenSkeleton />
  if (owner.isError || !owner.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />
  if (phrases.isError) return <LoadError message="인사 문구를 불러오지 못했어요." onRetry={() => phrases.refetch()} />

  const f = owner.data
  const nickname = ownerStore.get().nickname
  const list = phrases.data?.phrases ?? []
  const selected = list.find((p) => p.phraseId === picked) ?? list[0]
  // 모자랄 때 ②(다른 선물로 바꿈)로 끝났으면 카드에 한 줄이 자동으로 들어감
  const swapped = f.rules?.shortfallRule === 'SWITCH_GIFT' && f.rules.appliedRule === 'SHORTFALL'

  async function send() {
    if (!selected || !f.inviteUrl) return
    setSending(true)
    try {
      await shareService.saveClosingCard(f.fundingId, { phraseId: selected.phraseId })
      cardChoice.set(f.fundingId, selected.phraseId)
      const result = await shareViaKakao({
        title: `${nickname ? `${nickname} 님의 ` : ''}고마움 카드`,
        description: selected.text,
        url: f.inviteUrl,
        imageUrl: f.gift?.photoUrl,
      })
      if (result.ok) {
        void shareService
          .recordShareEvent({ fundingId: f.fundingId, shareType: 'CLOSING_CARD', channel: result.channel })
          .catch(() => undefined)
        if (result.channel === 'LINK_COPY') toast('링크를 복사했어요. 단톡방에 붙여 넣어 주세요.')
      } else {
        // 카카오 공유가 안 되면 링크 복사로 대신함(초대 화면과 같은 방식)
        if (await copyText(f.inviteUrl)) {
          void shareService
            .recordShareEvent({ fundingId: f.fundingId, shareType: 'CLOSING_CARD', channel: 'LINK_COPY' })
            .catch(() => undefined)
          toast('링크를 복사했어요. 단톡방에 붙여 넣어 주세요.')
        } else {
          toast('보내지 못했어요. 다시 시도해 주세요.')
        }
      }
    } catch (e) {
      toast(errorMessage(e, '카드를 저장하지 못했어요. 다시 시도해 주세요.'))
    } finally {
      setSending(false)
    }
  }

  return (
    <Screen title="고마움 카드">
      <AppBar backTo="/funding/closed" right={<OwnerMenu />} />
      <div className="scroll flex-1 px-6 pt-4 pb-6">
        <h2 className="title">
          고마운 마음을
          <br />
          카드에 담아 보세요
        </h2>
        <div className="mt-6 overflow-hidden rounded-xl2 bg-ink p-6">
          <div className="-rotate-2 rounded-l bg-paper p-5">
            <Logo height={13} alt="" />
            <p className="mt-3 text-[13px] text-ink2">{f.gift?.name}</p>
            <p className="mt-1 text-[18px] leading-snug font-bold tracking-tight break-keep">{selected?.text}</p>
            {swapped ? <p className="mt-2 text-[13px] text-accent">모인 만큼에 맞는 선물로 바꿨어요.</p> : null}
            <p className="mt-3 text-[13px] text-ink2">{nickname} 드림</p>
          </div>
        </div>
        <p className="mt-6 text-[15px] font-bold">인사 고르기</p>
        <div className="mt-3 space-y-2" role="radiogroup" aria-label="인사 고르기">
          {list.map((p) => (
            <Choice key={p.phraseId} checked={selected?.phraseId === p.phraseId} onSelect={() => {
                setPicked(p.phraseId)
                cardChoice.set(f.fundingId, p.phraseId)
              }}>
              {p.text}
            </Choice>
          ))}
        </div>
      </div>
      <BottomBar>
        <Button variant="kakao" loading={sending} disabled={!selected} onClick={() => void send()}>
          {kakaoShareLabel('chat')}
        </Button>
      </BottomBar>
    </Screen>
  )
}
