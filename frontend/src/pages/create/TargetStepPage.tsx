import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Field from '@/components/common/Field'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import StepScreen from '@/components/common/StepScreen'
import { useFromReview } from '@/hooks/useFromReview'
import { POLICY } from '@/config/policy'
import { useInitOnce } from '@/hooks/useInitOnce'
import { ownerKey, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { toNumber } from '@/utils/format'
import { useQueryClient } from '@tanstack/react-query'
import IconEyeClosed from '~icons/solar/eye-closed-linear'

function rangeError(value: number): string {
  if (value < POLICY.targetMin) return '목표 금액은 5만 원 이상이어야 열 수 있어요.'
  if (value > POLICY.targetMax) return '시범 운영 중에는 100만 원까지 열 수 있어요.'
  return ''
}

export default function TargetStepPage() {
  const navigate = useNavigate()
  const fromReview = useFromReview()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const [target, setTarget] = useState('')
  const [error, setError] = useState('')
  const [serverError, setServerError] = useState('')
  const [saving, setSaving] = useState(false)

  // 선물 가격이 미리 채워져 있음. 이미 정한 목표가 있으면 그 값
  useInitOnce(owner.data, (data) => {
    const initial = data.targetAmount ?? data.gift?.price ?? 0
    setTarget(initial ? initial.toLocaleString('ko-KR') : '')
  })

  function change(v: string, raw: string) {
    setTarget(v)
    // '0'은 서식이 지워 빈 칸이 되지만, 숫자를 쳤다면 바로 오류를 보여 줌(프로토타입 동작)
    setError(v || /[0-9]/.test(raw) ? rangeError(toNumber(v)) : '')
  }

  async function next() {
    setServerError('')
    const value = toNumber(target)
    const message = rangeError(value)
    setError(message)
    const fundingId = ownerStore.get().fundingId
    if (message || !fundingId) return
    setSaving(true)
    try {
      await fundingService.updateTarget(fundingId, {
        targetAmount: value,
        expectedFriendCount: owner.data?.expectedFriendCount ?? null,
      })
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate(fromReview ? '/new/review' : '/new/people')
    } catch (e) {
      setServerError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  return (
    <StepScreen title="목표 금액" step={2} onNext={next} loading={saving} error={serverError}>
      <h2 className="title">
        얼마를 모으면
        <br />
        선물을 살 수 있나요?
      </h2>
      <p className="sub">선물 가격이 미리 채워져 있어요. 배송비 등을 더해도 괜찮아요.</p>
      <div className="mt-8">
        <Field
          label="목표 금액"
          value={target}
          onChange={change}
          money
          hint="5만 원 이상, 100만 원까지 열 수 있어요 (시범 운영)."
          error={error}
        />
      </div>
      <div className="notice mt-6 flex gap-3">
        <IconEyeClosed width={20} height={20} className="mt-0.5 shrink-0 text-accent" aria-hidden="true" />
        <p>목표 금액은 친구 화면에 보이지 않아요. 나만 볼 수 있어요.</p>
      </div>
    </StepScreen>
  )
}
