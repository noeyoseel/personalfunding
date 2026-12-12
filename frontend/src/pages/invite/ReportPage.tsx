import { useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import AppBar from '@/components/common/AppBar'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Field from '@/components/common/Field'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Screen from '@/components/common/Screen'
import Sheet from '@/components/common/Sheet'
import { POLICY } from '@/config/policy'
import { useInviteToken } from '@/hooks/useInviteToken'
import { useInvitationSummary } from '@/hooks/useInvitation'
import { getErrorCode, invitationService } from '@/services/api'
import { inviteSession, reportStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { formatMoneyInput, toNumber, won } from '@/utils/format'
import { useQueryClient } from '@tanstack/react-query'

const AMOUNT_ERROR = '이 금액은 보탤 수 없어요. 더 작은 금액을 써 주세요.'
const ENDED_CODES = new Set(['FUNDING_CLOSED', 'DEADLINE_PASSED', 'FUNDING_NOT_OPEN'])

export default function ReportPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const token = useInviteToken()
  const summary = useInvitationSummary(token)
  const stored = token ? reportStore.get(token) : null
  const planned = inviteSession.get().planned
  // 같은 요청을 다시 보내도 한 건만 저장되도록 신고 ID는 화면에 들어올 때 한 번만 만듦
  const newReportId = useRef(crypto.randomUUID())

  const [nickname, setNickname] = useState(stored?.nickname ?? '')
  const [amount, setAmount] = useState(() => {
    const initial = stored?.amount ?? planned
    return initial ? initial.toLocaleString('ko-KR') : ''
  })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [serverError, setServerError] = useState('')
  const [endedNote, setEndedNote] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)

  if (!token) return <Navigate to="/invite/status?kind=notfound" replace />
  if (summary.isLoading) return <ScreenSkeleton />
  if (summary.isError || !summary.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => summary.refetch()} />

  const isEdit = Boolean(stored?.editToken)
  const ended = summary.data.status !== 'OPEN' || endedNote

  function validate(): boolean {
    const next: Record<string, string> = {}
    if (!nickname.trim()) next.nick = '주인공이 알아볼 별명을 써 주세요.'
    const v = toNumber(amount)
    if (!v) next.sentAmt = '0원보다 큰 금액을 써 주세요.'
    else if (v > POLICY.contributionMax) next.sentAmt = AMOUNT_ERROR
    setErrors(next)
    return Object.keys(next).length === 0
  }

  async function save() {
    if (!token) return
    const value = toNumber(amount)
    setSaving(true)
    setServerError('')
    try {
      let closed: boolean
      let reportId: string
      let editToken: string | null
      if (isEdit && stored?.editToken) {
        const res = await invitationService.updateMyReport(token, stored.reportId, stored.editToken, {
          nickname: nickname.trim(),
          amount: value,
        })
        closed = res.closed
        reportId = res.reportId
        editToken = stored.editToken
      } else {
        const res = await invitationService.createReport(token, {
          reportId: newReportId.current,
          nickname: nickname.trim(),
          amount: value,
        })
        closed = res.closed
        reportId = res.reportId
        editToken = res.editToken
      }
      reportStore.set(token, { reportId, editToken, nickname: nickname.trim(), amount: value })
      inviteSession.update({ pendingRemit: false, planned: value, thanks: { nickname: nickname.trim(), closed } })
      await queryClient.invalidateQueries({ queryKey: ['invitation', token] })
      navigate('/invite/thanks', { replace: true })
    } catch (e) {
      const code = getErrorCode(e)
      if (code === 'PARTICIPANT_LIMIT') navigate('/invite/status?kind=limit', { replace: true })
      else if (code && ENDED_CODES.has(code)) {
        setEndedNote(true)
        void queryClient.invalidateQueries({ queryKey: ['invitation', token] })
      } else if (code === 'INVALID_AMOUNT') setErrors({ sentAmt: AMOUNT_ERROR })
      else setServerError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  async function submit() {
    if (!token) return
    setServerError('')
    if (ended) {
      setEndedNote(true) // 끝난 뒤 신고는 받지 않음
      return
    }
    if (!validate()) return
    const value = toNumber(amount)
    // 처음 고른 금액과 다르게 보냈을 때만 큰 금액인지 다시 확인함(서버가 needsConfirm으로 알려 줌)
    if (value !== planned) {
      setSaving(true)
      try {
        const res = await invitationService.checkContributionAmount(token, { amount: value, method: 'CUSTOM' })
        setSaving(false)
        if (res.needsConfirm) {
          setConfirmOpen(true)
          return
        }
      } catch (e) {
        setSaving(false)
        if (getErrorCode(e) === 'INVALID_AMOUNT') setErrors({ sentAmt: AMOUNT_ERROR })
        else setServerError(errorMessage(e))
        return
      }
    }
    await save()
  }

  return (
    <Screen title="보냈어요 알리기">
      <AppBar backTo="/invite" />
      <div className="scroll flex-1 px-5 pt-4 pb-6">
        {ended ? (
          <div className="notice mb-5">
            펀딩은 끝났어요. 이미 보냈다면 주인공에게 직접 알려 주세요. 주인공이 통장과 맞춰 볼 때 더할 수 있어요.
          </div>
        ) : null}
        <h2 className="title">보내셨나요?</h2>
        <p className="sub">주인공이 알아볼 수 있게 알려 주세요. 실제로 보낸 금액을 써 주세요.</p>
        <div className="mt-7">
          <Field
            label="별명"
            value={nickname}
            onChange={(v) => {
              setNickname(v)
              setErrors((p) => ({ ...p, nick: '' }))
            }}
            maxLength={POLICY.nicknameMax}
            placeholder="예: 윤서"
            hint="실명이 아니어도 돼요."
            hintRight={`${nickname.length}/${POLICY.nicknameMax}`}
            error={errors.nick}
          />
        </div>
        <div className="mt-5">
          <Field
            label="보낸 금액"
            money
            value={amount}
            onChange={(v) => {
              setAmount(formatMoneyInput(v))
              setErrors((p) => ({ ...p, sentAmt: '' }))
            }}
            hint="처음에 고른 금액이 채워져 있어요. 다르게 보냈다면 고쳐 주세요."
            error={errors.sentAmt}
          />
        </div>
        <p className="hint mt-5">별명과 금액은 보태기에 필요한 정보예요. 다른 친구에게는 보이지 않아요.</p>
      </div>
      <BottomBar narrow className="space-y-2">
        {serverError ? (
          <p className="error mb-1 text-center" role="alert">
            {serverError}
          </p>
        ) : null}
        <Button loading={saving} onClick={() => void submit()}>
          보냈어요
        </Button>
        <Button variant="text" onClick={() => navigate('/invite/send')}>
          아직 안 보냈어요
        </Button>
      </BottomBar>

      <Sheet open={confirmOpen} modal title={`${won(toNumber(amount))}이 맞나요?`} onClose={() => setConfirmOpen(false)}>
        <p className="mt-2 text-[15px] text-ink2">금액을 한 번 더 확인해 주세요.</p>
        <div className="mt-6 space-y-2">
          <Button
            onClick={() => {
              setConfirmOpen(false)
              void save()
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
