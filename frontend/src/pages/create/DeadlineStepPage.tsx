import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Field from '@/components/common/Field'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import StepScreen from '@/components/common/StepScreen'
import { POLICY } from '@/config/policy'
import { useInitOnce } from '@/hooks/useInitOnce'
import { ownerKey, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { defaultDeadlineFor, toDatetimeLocal, toIsoDate } from '@/utils/format'
import { useQueryClient } from '@tanstack/react-query'

export default function DeadlineStepPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const [birthday, setBirthday] = useState('')
  const [deadline, setDeadline] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [serverError, setServerError] = useState('')
  const [saving, setSaving] = useState(false)

  // 고를 수 있는 생일 범위: 오늘 ~ 30일 뒤(화면에 들어올 때 한 번 정함)
  const [range] = useState(() => {
    const min = new Date()
    const max = new Date()
    max.setDate(max.getDate() + POLICY.birthdayWithinDays)
    return { min: toIsoDate(min), max: toIsoDate(max) }
  })

  useInitOnce(owner.data, (data) => {
    if (data.birthday) setBirthday(data.birthday)
    if (data.deadlineAt) setDeadline(toDatetimeLocal(data.deadlineAt))
    // 생일만 있고 마감이 없으면 문구대로 생일 전날 밤으로 맞춰 둠
    else if (data.birthday) setDeadline(defaultDeadlineFor(data.birthday))
  })

  function check(b: string, d: string): Record<string, string> {
    const next: Record<string, string> = {}
    if (!b) next.bday = '생일을 넣어 주세요.'
    else if (b < range.min) next.bday = '다가오는 생일 날짜를 넣어 주세요.'
    else if (b > range.max) next.bday = '생일 30일 전부터 열 수 있어요.'
    if (!d || new Date(d).getTime() <= Date.now()) next.deadline = '마감 시각은 지금보다 뒤로 정해 주세요.'
    return next
  }

  /** 오류가 뜬 칸만 새 값으로 다시 봄: 바로잡으면 문구가 사라짐(verify-po-3 N-02). 서버 오류 문구도 지움 */
  function recheck(b: string, d: string) {
    setServerError('')
    setErrors((prev) => {
      if (Object.keys(prev).length === 0) return prev
      const now = check(b, d)
      const kept: Record<string, string> = {}
      for (const key of Object.keys(prev)) if (now[key]) kept[key] = now[key]
      return kept
    })
  }

  /** 생일을 바꾸면 마감을 생일 전날 23:59로 맞춰 줌(바꿔도 괜찮음) */
  function changeBirthday(v: string) {
    setBirthday(v)
    const d = v ? defaultDeadlineFor(v) : deadline
    if (v) setDeadline(d)
    recheck(v, d)
  }

  function changeDeadline(v: string) {
    setDeadline(v)
    recheck(birthday, v)
  }

  function validate(): boolean {
    const next = check(birthday, deadline)
    setErrors(next)
    return Object.keys(next).length === 0
  }

  async function next() {
    setServerError('')
    const fundingId = ownerStore.get().fundingId
    if (!fundingId || !validate()) return
    setSaving(true)
    try {
      await fundingService.updateDeadline(fundingId, { birthday, deadlineAt: new Date(deadline).toISOString() })
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate('/new/review')
    } catch (e) {
      setServerError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  return (
    <StepScreen title="생일, 마감" step={6} onNext={next} loading={saving} error={serverError}>
      <h2 className="title">
        생일과 마감을
        <br />
        알려 주세요
      </h2>
      <div className="mt-8">
        <Field
          label="생일"
          type="date"
          value={birthday}
          min={range.min}
          max={range.max}
          onChange={changeBirthday}
          hint="생일 30일 전부터 열 수 있어요."
          error={errors.bday}
        />
      </div>
      <div className="mt-5">
        <Field
          label="마감"
          type="datetime-local"
          value={deadline}
          onChange={changeDeadline}
          hint="생일 전날 밤으로 맞춰 뒀어요. 바꿔도 괜찮아요. 연 뒤에는 바꿀 수 없어요."
          error={errors.deadline}
        />
      </div>
    </StepScreen>
  )
}
