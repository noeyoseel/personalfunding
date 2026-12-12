import { useNavigate, useSearchParams } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Logo from '@/components/common/Logo'
import Screen from '@/components/common/Screen'
import SiteLinks from '@/components/common/SiteLinks'
import { usableLink } from '@/config/links'
import { useClosingCard } from '@/hooks/useInvitation'
import { useInviteToken } from '@/hooks/useInviteToken'
import IconHourglass from '~icons/solar/hourglass-linear'
import IconOpen from '~icons/solar/arrow-right-up-linear'

type Kind = 'full' | 'closed' | 'notfound' | 'limit'

const COPY: Record<Kind, { title: string; body: string; refund: boolean }> = {
  full: { title: '이미 다 모였어요', body: '보내지 않아도 돼요.', refund: true },
  closed: {
    title: '마감됐어요',
    body: '마감 시각이 지났어요. 보내지 않아도 돼요. 이미 보냈다면 주인공에게 직접 알려 주세요.',
    refund: true,
  },
  notfound: { title: '펀딩을 찾을 수 없어요', body: '링크를 다시 확인해 주세요.', refund: false },
  limit: { title: '참여 인원이 다 찼어요', body: '마음만으로도 고마워요.', refund: false },
}

/** 친구가 볼 수 있는 끝난 · 없는 · 가득 찬 상태. 보태기 · 받을 곳은 어떤 경우에도 보이지 않음(NFR-03) */
export default function StatusPage() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const token = useInviteToken()
  const raw = params.get('kind')
  const kind: Kind = raw === 'full' || raw === 'closed' || raw === 'limit' ? raw : 'notfound'
  const copy = COPY[kind]
  const card = useClosingCard(token, kind === 'full' || kind === 'closed')
  // 친구 설문 주소가 비었거나 임시 주소면 링크째 숨김(D-11)
  const friendSurvey = usableLink(card.data?.surveyUrl)

  return (
    <Screen title={copy.title}>
      <div className="scroll flex flex-1 flex-col justify-center px-6">
        <div className="grid h-16 w-16 place-items-center rounded-full bg-soft">
          <IconHourglass width={30} height={30} className="text-accent" aria-hidden="true" />
        </div>
        <h1 className="mt-6 text-[26px] leading-[1.3] font-bold tracking-tight">{copy.title}</h1>
        <p className="mt-3 text-[16px] leading-relaxed text-ink2">{copy.body}</p>
        {copy.refund ? <p className="mt-3 text-[15px] leading-relaxed text-ink2">돌려받을 일이 있으면 주인공에게 직접 말해 주세요.</p> : null}

        {card.data ? (
          <div className="mt-6 overflow-hidden rounded-xl2 bg-ink p-5">
            <div className="rounded-l bg-paper p-5">
              <Logo height={13} alt="" />
              {card.data.photoUrl ? <img src={card.data.photoUrl} alt="" className="mt-3 aspect-[4/3] w-full rounded-m object-cover" /> : null}
              <p className="mt-3 text-[18px] leading-snug font-bold tracking-tight break-keep">{card.data.phrase}</p>
              {card.data.extraLine ? <p className="mt-2 text-[13px] text-accent">{card.data.extraLine}</p> : null}
              {friendSurvey ? (
              <a
                href={friendSurvey}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 inline-flex min-h-[32px] items-center gap-1 text-[13px] text-ink2 underline underline-offset-4"
              >
                친구용 짧은 설문
                <IconOpen width={14} height={14} aria-hidden="true" />
                <span className="sr-only">(새 창으로 열림)</span>
              </a>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
      <SiteLinks className="px-6 pb-4" />
      <BottomBar>
        <Button variant="line" onClick={() => navigate('/')}>
          wishmoa 알아보기
        </Button>
      </BottomBar>
    </Screen>
  )
}
