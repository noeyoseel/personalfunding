import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Choice from '@/components/common/Choice'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import StepScreen from '@/components/common/StepScreen'
import { useFromReview } from '@/hooks/useFromReview'
import { useInitOnce } from '@/hooks/useInitOnce'
import { ownerKey, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import type { ShortfallRule, SurplusRule } from '@/types/funding'
import { errorMessage } from '@/utils/errors'
import { OVER_TEXT, SHORT_TEXT } from '@/utils/rules'
import { useQueryClient } from '@tanstack/react-query'

const SHORT_ORDER: ShortfallRule[] = ['OWNER_COVERS', 'SWITCH_GIFT']
const OVER_ORDER: SurplusRule[] = ['SPEND_ON_GIFT', 'OWNER_RETURNS']

export default function RulesStepPage() {
  const navigate = useNavigate()
  const fromReview = useFromReview()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const [short, setShort] = useState<ShortfallRule | null>(null)
  const [over, setOver] = useState<SurplusRule | null>(null)
  const [saving, setSaving] = useState(false)
  const [serverError, setServerError] = useState('')

  useInitOnce(owner.data, (data) => {
    if (data.rules) {
      setShort(data.rules.shortfallRule)
      setOver(data.rules.surplusRule)
    }
  })

  const done = short !== null && over !== null

  async function next() {
    setServerError('')
    const fundingId = ownerStore.get().fundingId
    if (!fundingId || !short || !over) return
    setSaving(true)
    try {
      await fundingService.updateRules(fundingId, { shortfallRule: short, surplusRule: over })
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate(fromReview ? '/new/review' : '/new/deadline')
    } catch (e) {
      setServerError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  return (
    <StepScreen title="모자랄 때, 남을 때" step={5} onNext={next} nextDisabled={!done} loading={saving} error={serverError}>
      <h2 className="title">
        미리 정해 두면
        <br />
        어색할 일이 없어요
      </h2>
      <p className="mt-8 text-[15px] font-bold">목표보다 모자라면</p>
      <div className="mt-3 space-y-2" role="radiogroup" aria-label="모자랄 때">
        {SHORT_ORDER.map((v) => (
          <Choice key={v} checked={short === v} onSelect={() => setShort(v)}>
            {SHORT_TEXT[v].label}
          </Choice>
        ))}
      </div>
      <p className="mt-7 text-[15px] font-bold">목표보다 남으면</p>
      <div className="mt-3 space-y-2" role="radiogroup" aria-label="남을 때">
        {OVER_ORDER.map((v) => (
          <Choice key={v} checked={over === v} onSelect={() => setOver(v)}>
            {OVER_TEXT[v].label}
          </Choice>
        ))}
      </div>
      <p className="hint mt-5">고른 내용은 친구 화면에 한 줄로 보여요. 연 뒤에는 바꿀 수 없어요.</p>
      {!done ? <p className="error">두 가지 모두 골라 주세요.</p> : null}
    </StepScreen>
  )
}
