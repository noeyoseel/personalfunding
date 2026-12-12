import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Screen from '@/components/common/Screen'
import OwnerMenu from '@/components/owner/OwnerMenu'
import { ownerKey, useCreateFunding } from '@/hooks/useOwner'
import { fundingService, getErrorCode } from '@/services/api'
import { ownerStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { useQueryClient } from '@tanstack/react-query'
import IconArrow from '~icons/solar/arrow-right-linear'

const STEPS = [
  { no: '01', title: '갖고 싶은 선물을 올려요', body: '사진, 이름, 함께할 친구 수를 정해요.' },
  { no: '02', title: '단톡방에 링크를 보내요', body: '친구들은 앱 설치 없이 바로 열어요.' },
  { no: '03', title: '친구들이 형편대로 보태요', body: '돈은 내 통장으로 바로 와요.' },
] as const

export default function StartPage() {
  const navigate = useNavigate()
  const owner = ownerStore.use()
  const create = useCreateFunding()
  const queryClient = useQueryClient()
  const [error, setError] = useState('')
  const [checking, setChecking] = useState(false)
  // 1년 1번 제한이면 지난 펀딩으로 가는 길을 함께 보임(verify-sp-3 U-N1)
  const [yearly, setYearly] = useState(false)

  /** 저장된 펀딩 번호가 작성 중(DRAFT)인지. 내 펀딩 기록에서 고른 끝난 펀딩을 초안으로 착각하지 않게 함(명세 2.3) */
  async function isDraft(fundingId: string): Promise<boolean> {
    try {
      const f = await queryClient.fetchQuery({
        queryKey: ownerKey(fundingId),
        queryFn: () => fundingService.getOwnerFunding(fundingId),
        staleTime: 0,
      })
      return f.status === 'DRAFT'
    } catch {
      return false
    }
  }

  async function go() {
    setError('')
    setYearly(false)
    // 이미 만든 초안이 있으면 새로 만들지 않고 이어서 씀. 초안이 아니면 서버 판단(YEARLY_LIMIT 등)을 따름
    if (owner.fundingId) {
      setChecking(true)
      const draft = await isDraft(owner.fundingId)
      setChecking(false)
      if (draft) {
        navigate('/new/gift')
        return
      }
    }
    create.mutate(
      { occasion: 'BIRTHDAY', ownerNickname: owner.nickname || '주인공' },
      {
        onSuccess: (res) => {
          ownerStore.update({ fundingId: res.fundingId })
          navigate('/new/gift')
        },
        onError: (e) => {
          const code = getErrorCode(e)
          if (code === 'ACTIVE_FUNDING_EXISTS') navigate('/funding')
          else if (code === 'YEARLY_LIMIT') {
            setYearly(true)
            setError("생일 펀딩은 1년에 1번 열 수 있어요. 지난 펀딩은 '내 펀딩 기록'에서 볼 수 있어요.")
          } else setError(errorMessage(e))
        },
      },
    )
  }

  return (
    <Screen title="시작하기">
      <div className="scroll flex-1 px-6 pt-8">
        <div className="-mt-3 -mr-3 flex items-center justify-between gap-2">
          <p className="text-[14px] font-medium text-accent">{owner.nickname ? `${owner.nickname} 님, 반가워요` : '반가워요'}</p>
          <OwnerMenu />
        </div>
        <h1 className="mt-2 text-[28px] leading-[1.3] font-bold tracking-tight">
          이번 생일엔
          <br />
          원하는 선물을 받아 봐요
        </h1>
        <ol className="mt-10 space-y-3">
          {STEPS.map((s) => (
            <li key={s.no} className="card flex gap-4 p-5">
              <span className="font-en mt-0.5 text-[22px] leading-none font-bold text-numeral">{s.no}</span>
              <div>
                <p className="font-bold">{s.title}</p>
                <p className="mt-1 text-[14px] text-ink2">{s.body}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
      <BottomBar className="pt-4">
        {error ? (
          <div className="mb-3 text-center">
            <p className="error" role="alert">
              {error}
            </p>
            {yearly ? (
              <button
                type="button"
                className="min-h-[44px] px-2 text-[14px] font-semibold text-accent underline underline-offset-4"
                onClick={() => navigate('/funding/history')}
              >
                내 펀딩 기록 보기
              </button>
            ) : null}
          </div>
        ) : null}
        <Button loading={create.isPending || checking} onClick={() => void go()}>
          선물 올리러 가기
          <IconArrow width={20} height={20} aria-hidden="true" />
        </Button>
      </BottomBar>
    </Screen>
  )
}
