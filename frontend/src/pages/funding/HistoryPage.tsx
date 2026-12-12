import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import AppBar from '@/components/common/AppBar'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Screen from '@/components/common/Screen'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import type { MyFundingItem } from '@/types/funding'
import IconGift from '~icons/solar/gift-linear'
import IconRight from '~icons/solar/alt-arrow-right-linear'

/** ISO 시각 -> "2026년 12월 18일". 1년에 1번 여는 펀딩이라 카드마다 해가 다를 수 있어 연도를 늘 붙임(verify-sp-3 U-N3) */
function monthDay(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getFullYear()}년 ${d.getMonth() + 1}월 ${d.getDate()}일`
}

/** 카드 상태 글자 · 날짜 줄(명세 2.3). 주인공 본인 화면이지만 금액은 넣지 않음 */
function describe(item: MyFundingItem): { label: string; date: string; tone: 'live' | 'paused' | 'ended' | 'done' } {
  // 상태 글자는 짧은 명사로 통일(담당자 결정 2026-12-12, verify-sp-4 4장 #1). 색 강약은 TONE
  if (item.status === 'OPEN') return { label: '모으는 중', date: `${monthDay(item.deadlineAt)} 마감`, tone: 'live' }
  if (item.status === 'PAUSED') return { label: '잠시 멈춤', date: `${monthDay(item.deadlineAt)} 마감`, tone: 'paused' }
  if (item.receiptConfirmedAt) return { label: '받기 끝', date: `${monthDay(item.receiptConfirmedAt)} 마무리`, tone: 'done' }
  return {
    label: item.status === 'CLOSED_GOAL' ? '다 모임' : '마감',
    date: item.closedAt ? `${monthDay(item.closedAt)} 끝남` : '',
    tone: 'ended',
  }
}

/**
 * 상태 표시의 힘(verify-sp-3 A-N1): 지금 모으는 중이 가장 눈에 띄고(코랄 채움 + 차콜 글자),
 * 멈춤은 옅은 강조, 끝남 · 마무리는 연한 회색 면 + 보조 글자로 차분하게(마무리가 가장 조용함)
 */
const TONE: Record<ReturnType<typeof describe>['tone'], string> = {
  live: 'bg-rosy text-ink font-bold',
  paused: 'border border-peach bg-soft text-accent font-semibold',
  ended: 'bg-disabled-bg text-ink2 font-semibold',
  done: 'bg-disabled-bg text-ink3 font-medium',
}

/** 내 펀딩 기록(D-09): 받음 확인을 마친 펀딩도 다시 찾아 마무리 · 고마움 카드로 갈 수 있게 함 */
export default function HistoryPage() {
  const navigate = useNavigate()
  const history = useQuery({
    queryKey: ['my-fundings'],
    queryFn: fundingService.listMyFundings,
    staleTime: 0,
    refetchOnMount: 'always',
  })

  function open(item: MyFundingItem) {
    ownerStore.update({ fundingId: item.fundingId })
    navigate(item.receiptConfirmedAt ? '/funding/closed' : '/funding')
  }

  const items = history.data?.items ?? []

  return (
    <Screen title="내 펀딩 기록">
      <AppBar />
      {history.isLoading ? (
        <ScreenSkeleton />
      ) : history.isError ? (
        <LoadError message="기록을 불러오지 못했어요." onRetry={() => void history.refetch()} />
      ) : (
        <>
          <div className="scroll flex-1 px-6 pt-4 pb-6">
            <h1 className="title">내 펀딩 기록</h1>
            {items.length === 0 ? (
              <p className="sub">아직 연 펀딩이 없어요.</p>
            ) : (
              <>
                <p className="sub">눌러서 지난 펀딩을 다시 볼 수 있어요.</p>
                <ul className="mt-6 space-y-3">
                  {items.map((item) => {
                    const d = describe(item)
                    return (
                      <li key={item.fundingId}>
                        <button type="button" className="card flex w-full items-center gap-4 p-4 text-left" onClick={() => open(item)}>
                          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-l bg-soft" aria-hidden="true">
                            <IconGift width={22} height={22} className="text-rosy" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-[16px] font-bold">{item.giftName || '이름 없는 선물'}</span>
                            <span className="mt-1 flex flex-wrap items-center gap-2">
                              <span className={`inline-flex h-6 items-center rounded-full px-2.5 text-[12px] ${TONE[d.tone]}`}>
                                {d.label}
                              </span>
                              {d.date ? <span className="text-[13px] text-ink2">{d.date}</span> : null}
                            </span>
                          </span>
                          <IconRight width={20} height={20} className="shrink-0 text-ink3" aria-hidden="true" />
                        </button>
                      </li>
                    )
                  })}
                </ul>
              </>
            )}
          </div>
          {items.length === 0 ? (
            <BottomBar>
              <Button onClick={() => navigate('/start')}>선물 올리러 가기</Button>
            </BottomBar>
          ) : null}
        </>
      )}
    </Screen>
  )
}
