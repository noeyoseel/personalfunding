import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import AppBar from '@/components/common/AppBar'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Screen from '@/components/common/Screen'
import Sheet from '@/components/common/Sheet'
import { POLICY } from '@/config/policy'
import { useInviteToken } from '@/hooks/useInviteToken'
import { useInvitationSummary } from '@/hooks/useInvitation'
import { getErrorCode, invitationService } from '@/services/api'
import { inviteSession } from '@/store'
import type { AmountMethod } from '@/types/funding'
import { errorMessage } from '@/utils/errors'
import { formatMoneyInput, man, toNumber, won } from '@/utils/format'

const AMOUNT_ERROR = '이 금액은 보탤 수 없어요. 더 작은 금액을 써 주세요.'

export default function AmountPage() {
  const navigate = useNavigate()
  const token = useInviteToken()
  const summary = useInvitationSummary(token)
  const [text, setText] = useState(() => {
    const planned = inviteSession.get().planned
    return planned ? planned.toLocaleString('ko-KR') : ''
  })
  const [checking, setChecking] = useState(false)
  const [serverError, setServerError] = useState('')
  // '0'은 칸이 비어 보이지만 숫자를 쳤다는 표시(즉시 오류용)
  const [zeroTyped, setZeroTyped] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)

  if (!token) return <Navigate to="/invite/status?kind=notfound" replace />
  if (summary.isLoading) return <ScreenSkeleton />
  if (summary.isError || !summary.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => summary.refetch()} />
  if (summary.data.status !== 'OPEN') return <Navigate to={`/invite/status?kind=${summary.data.status === 'CLOSED_GOAL' ? 'full' : 'closed'}`} replace />

  const recommended = summary.data.recommendedAmounts
  const value = toNumber(text)
  // 1원 이상, 공통 상한까지만 화면에서 검사함(목표 금액으로 판단하지 않음: dev-plan 5.5 A4)
  const error = (text || zeroTyped) && (!value || value > POLICY.contributionMax) ? (value ? AMOUNT_ERROR : '0원보다 큰 금액을 써 주세요.') : serverError
  const chipIndex = recommended.indexOf(value)
  const method: AmountMethod = chipIndex >= 0 && chipIndex < 3 ? (`RECOMMENDED_${chipIndex + 1}` as AmountMethod) : 'CUSTOM'
  const ready = value > 0 && value <= POLICY.contributionMax

  function proceed() {
    inviteSession.update({ planned: value })
    navigate('/invite/send')
  }

  async function next() {
    setServerError('')
    if (!ready || !token) return
    setChecking(true)
    try {
      const res = await invitationService.checkContributionAmount(token, { amount: value, method })
      if (res.needsConfirm) setConfirmOpen(true)
      else proceed()
    } catch (e) {
      setServerError(getErrorCode(e) === 'INVALID_AMOUNT' ? AMOUNT_ERROR : errorMessage(e))
    } finally {
      setChecking(false)
    }
  }

  return (
    <Screen title="보탤 금액">
      <AppBar backTo="/invite" />
      <div className="scroll flex-1 px-5 pt-4 pb-6">
        <h2 className="title">얼마를 보탤까요?</h2>
        <p className="sub">형편대로 보태 주세요.</p>
        <div className="mt-7 grid grid-cols-3 gap-2" role="radiogroup" aria-label="추천 금액">
          {recommended.map((v) => (
            <button
              key={v}
              type="button"
              role="radio"
              aria-checked={value === v}
              className={`chip ${value === v ? 'on' : ''}`}
              onClick={() => {
                setServerError('')
                setZeroTyped(false)
                setText(v.toLocaleString('ko-KR'))
              }}
            >
              {man(v)} 원<span className="mt-0.5 text-[11px] font-medium text-ink3">추천</span>
            </button>
          ))}
        </div>
        <div className="mt-6">
          <label className="label" htmlFor="amt">
            직접 쓰기
          </label>
          <div className="relative">
            <input
              id="amt"
              className={`field pr-10 text-right font-semibold ${error ? 'bad' : ''}`}
              inputMode="numeric"
              placeholder="0"
              value={text}
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? 'amt-err' : undefined}
              onChange={(e) => {
                setServerError('')
                setZeroTyped(/[0-9]/.test(e.target.value) && !toNumber(e.target.value))
                setText(formatMoneyInput(e.target.value))
              }}
            />
            <span className="absolute top-1/2 right-4 -translate-y-1/2 text-ink2" aria-hidden="true">
              원
            </span>
          </div>
          {error ? (
            <p id="amt-err" className="error" role="alert">
              {error}
            </p>
          ) : null}
        </div>
      </div>
      <BottomBar narrow>
        <Button disabled={!ready} loading={checking} onClick={() => void next()}>
          {ready ? `${won(value)} 보태기` : '다음'}
        </Button>
      </BottomBar>

      <Sheet open={confirmOpen} modal title={`${won(value)}이 맞나요?`} onClose={() => setConfirmOpen(false)}>
        <p className="mt-2 text-[15px] text-ink2">금액을 한 번 더 확인해 주세요.</p>
        <div className="mt-6 space-y-2">
          <Button
            onClick={() => {
              setConfirmOpen(false)
              proceed()
            }}
          >
            맞아요
          </Button>
          <Button variant="text" onClick={() => setConfirmOpen(false)}>
            다시 정하기
          </Button>
        </div>
      </Sheet>
    </Screen>
  )
}
