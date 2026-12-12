import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import StepScreen from '@/components/common/StepScreen'
import { useFromReview } from '@/hooks/useFromReview'
import { POLICY } from '@/config/policy'
import { useInitOnce } from '@/hooks/useInitOnce'
import { ownerKey, useBurden, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { man } from '@/utils/format'
import { useQueryClient } from '@tanstack/react-query'
import IconMinus from '~icons/solar/minus-circle-linear'
import IconPlus from '~icons/solar/add-circle-linear'

export default function PeopleStepPage() {
  const navigate = useNavigate()
  const fromReview = useFromReview()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const [people, setPeople] = useState<number>(POLICY.peopleDefault)
  const [saving, setSaving] = useState(false)
  const [serverError, setServerError] = useState('')
  const fundingId = ownerStore.use().fundingId
  const target = owner.data?.targetAmount ?? 0
  const burden = useBurden(fundingId, target, people)

  useInitOnce(owner.data, (data) => {
    if (data.expectedFriendCount) setPeople(data.expectedFriendCount)
  })

  const change = (n: number) => setPeople(Math.min(POLICY.peopleMax, Math.max(POLICY.peopleMin, n)))

  async function next() {
    setServerError('')
    if (!fundingId || !target) return
    setSaving(true)
    try {
      await fundingService.updateTarget(fundingId, { targetAmount: target, expectedFriendCount: people })
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate(fromReview ? '/new/review' : '/new/receiver')
    } catch (e) {
      setServerError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  return (
    <StepScreen title="함께할 인원" step={3} onNext={next} loading={saving} nextDisabled={!target} error={serverError}>
      <h2 className="title">
        몇 명의 친구와
        <br />
        함께할까요?
      </h2>
      <p className="sub">단톡방 인원을 생각해 보세요. 1 ~ 50명까지 정할 수 있어요.</p>
      <div className="card mt-8 flex items-center justify-between p-5">
        <button
          type="button"
          className="grid h-11 w-11 place-items-center rounded-m border border-line disabled:opacity-40"
          aria-label="한 명 줄이기"
          disabled={people <= POLICY.peopleMin}
          onClick={() => change(people - 1)}
        >
          <IconMinus width={22} height={22} aria-hidden="true" />
        </button>
        <p className="text-[32px] font-bold tracking-tight" aria-live="polite">
          <span>{people}</span>
          <span className="ml-1 text-[18px] font-semibold text-ink2">명</span>
        </p>
        <button
          type="button"
          className="grid h-11 w-11 place-items-center rounded-m border border-line disabled:opacity-40"
          aria-label="한 명 늘리기"
          disabled={people >= POLICY.peopleMax}
          onClick={() => change(people + 1)}
        >
          <IconPlus width={22} height={22} aria-hidden="true" />
        </button>
      </div>
      <div className="mt-4 rounded-xl2 bg-rosy p-6">
        <p className="text-[14px] font-medium">한 사람 몫</p>
        <p className="mt-1 text-[30px] font-bold tracking-tight">
          {burden.data ? (
            <>
              약 <span>{man(burden.data.perPersonAmount)}</span> 원
            </>
          ) : (
            <span aria-busy="true">…</span>
          )}
        </p>
        <p className="mt-2 text-[13px] leading-relaxed">
          이 금액은 나만 봐요. 친구 화면에는 추천 금액 버튼으로만 보여요.
        </p>
      </div>
    </StepScreen>
  )
}
