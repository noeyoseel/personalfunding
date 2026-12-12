import { useEffect, useRef, useState, type MouseEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import Field from '@/components/common/Field'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import StepScreen from '@/components/common/StepScreen'
import { useInitOnce } from '@/hooks/useInitOnce'
import { useFromReview } from '@/hooks/useFromReview'
import { BANKS } from '@/config/banks'
import { ownerKey, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService, getErrorCode } from '@/services/api'
import { receiverDraft, ownerStore } from '@/store'
import type { ReceiverType } from '@/types/funding'
import { codeMessage, errorMessage, LINK_SPACE_MESSAGE, TOSS_LINK_MESSAGE } from '@/utils/errors'
import { checkTransferLink, type TransferLinkCheck } from '@/utils/link'
import { useQueryClient } from '@tanstack/react-query'
import IconOpen from '~icons/solar/arrow-right-up-linear'

/** 링크 칸 아래 문구(미리 검사 결과별). 서버가 최종 판단하고, 같은 코드의 문구를 씀(D-12, 명세 5.3) */
function linkMessage(check: TransferLinkCheck): string {
  if (check === 'TOSS') return TOSS_LINK_MESSAGE
  if (check === 'SPACE') return LINK_SPACE_MESSAGE
  if (check === 'UNSUPPORTED') return codeMessage('UNSUPPORTED_LINK_HOST')
  if (check === 'OK') return ''
  return codeMessage('INVALID_LINK')
}

/** 받을 곳 선택지: 계좌번호가 먼저이고 처음 고른 값(D-12) */
const OPTIONS = [
  ['BANK_ACCOUNT', '계좌번호', '추천 · 어느 송금 앱으로도 받을 수 있어요'],
  ['TRANSFER_LINK', '카카오페이 송금 링크', 'qr.kakaopay.com으로 시작하는 내 송금 링크'],
] as const

export default function ReceiverStepPage() {
  const navigate = useNavigate()
  const fromReview = useFromReview()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()

  // 송금 앱에 다녀온 뒤에도 입력이 남도록 이 탭의 임시 보관값으로 시작함
  const draft = receiverDraft.get()
  const hadDraftType = useRef(draft.type !== null)
  const [type, setType] = useState<ReceiverType>(draft.type ?? 'BANK_ACCOUNT')
  const [link, setLink] = useState(draft.link)
  const [opened, setOpened] = useState(draft.opened)
  const [checked, setChecked] = useState(draft.checked)
  const [bankCode, setBankCode] = useState(draft.bankCode)
  const [accountNumber, setAccountNumber] = useState(draft.accountNumber)
  const [holderName, setHolderName] = useState(draft.holderName)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [serverError, setServerError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    receiverDraft.set({ type, link, opened, checked, bankCode, accountNumber, holderName })
  }, [type, link, opened, checked, bankCode, accountNumber, holderName])

  const saved = owner.data?.receiver ?? null

  // 임시 보관값이 없으면 저장된 받을 곳의 유형으로 시작함
  useInitOnce(owner.data, (data) => {
    if (!hadDraftType.current && data.receiver) setType(data.receiver.type)
  })

  // 저장된 값에서 유형도 바꾸지 않고 칸도 비었을 때만 "손대지 않음"
  const untouched = !link && !accountNumber && !holderName && !bankCode && (!saved || type === saved.type)

  function changeLink(v: string) {
    setLink(v)
    setOpened(false)
    setChecked(false)
    setErrors(({ payLink: _drop, ...rest }) => rest)
  }

  function switchToAccount() {
    setType('BANK_ACCOUNT')
    setErrors({})
    setServerError('')
  }

  function validate(): boolean {
    const next: Record<string, string> = {}
    if (type === 'TRANSFER_LINK') {
      if (linkCheck !== 'OK') next.payLink = linkMessage(linkCheck)
      if (!checked) next.linkChecked = '직접 열어서 확인해 주세요.'
    } else {
      if (!bankCode) next.bank = '이 칸을 채워 주세요.'
      if (!/^[0-9-]{6,30}$/.test(accountNumber)) next.accNo = '이 칸을 채워 주세요.'
      if (!holderName.trim()) next.accName = '이 칸을 채워 주세요.'
    }
    setErrors(next)
    return Object.keys(next).length === 0
  }

  /** 화면 미리 검사: 형식은 맞지만 허용 호스트가 아니면 "직접 열어 보기" 전에 바로 칸 아래 안내(명세 5.2) */
  const linkCheck = checkTransferLink(link)
  const linkValid = linkCheck === 'OK'
  // 띄어쓰기가 섞인 붙여넣기도 바로 알림(QA M-3)
  const hostBlocked = linkCheck === 'TOSS' || linkCheck === 'UNSUPPORTED' || linkCheck === 'SPACE'
  const payLinkError = errors.payLink || (hostBlocked ? linkMessage(linkCheck) : '')

  /** 송금 링크를 새 탭으로 열어 받는 사람 이름을 확인함(이 화면의 입력은 그대로 남음) */
  function onOpenLink(e: MouseEvent<HTMLAnchorElement>) {
    if (!linkValid) {
      e.preventDefault()
      setErrors({ payLink: linkMessage(linkCheck) })
      return
    }
    setErrors({})
    setOpened(true)
  }

  async function next() {
    setServerError('')
    const fundingId = ownerStore.get().fundingId
    if (!fundingId) return
    // 이미 저장된 받을 곳이 있고 아무것도 고치지 않았으면 그대로 둠
    if (saved && untouched) {
      navigate(fromReview ? '/new/review' : '/new/rules')
      return
    }
    if (!validate()) return
    setSaving(true)
    try {
      await fundingService.saveReceiver(
        fundingId,
        type === 'TRANSFER_LINK'
          ? { type, transferLink: link.trim(), ownerConfirmed: true }
          : { type, bankCode, accountNumber, holderName: holderName.trim() },
      )
      receiverDraft.clear()
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate(fromReview ? '/new/review' : '/new/rules')
    } catch (e) {
      // 칸에 붙는 오류는 칸 아래에, 그 밖은 화면 아래 공통 오류로(명세 5.3)
      const code = getErrorCode(e)
      if (code === 'UNSUPPORTED_LINK_HOST' || code === 'INVALID_LINK') {
        // 화면 미리 검사와 같은 갈래면 그 문구(toss.me · 띄어쓰기)를, 아니면 코드 문구를 씀
        const sameKind = code === 'UNSUPPORTED_LINK_HOST' ? linkCheck === 'TOSS' : linkCheck === 'SPACE'
        setErrors({ payLink: sameKind ? linkMessage(linkCheck) : codeMessage(code) })
      } else if (code === 'SELF_CHECK_REQUIRED') {
        setErrors({ linkChecked: codeMessage(code) })
      } else if (code === 'INVALID_ACCOUNT') {
        setErrors({ accNo: codeMessage(code) })
      } else {
        setServerError(errorMessage(e))
      }
    } finally {
      setSaving(false)
    }
  }

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  return (
    <StepScreen title="받을 곳" step={4} onNext={next} loading={saving} error={serverError}>
      <h2 className="title">
        친구들이 어디로
        <br />
        보내면 될까요?
      </h2>
      <p className="sub">돈은 내 통장으로 바로 와요. wishmoa는 돈을 맡지 않아요.</p>
      <div className="mt-6 space-y-3" role="radiogroup" aria-label="받을 곳">
        {OPTIONS.map(([value, title, desc]) => (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={type === value}
            className={`option ${type === value ? 'on' : ''}`}
            onClick={() => {
              setType(value)
              setErrors({})
              setServerError('')
            }}
          >
            <span className="radio" aria-hidden="true" />
            <span>
              <span className="block font-bold">{title}</span>
              <span className="mt-0.5 block text-[14px] text-ink2">{desc}</span>
            </span>
          </button>
        ))}
      </div>
      {saved && untouched ? (
        <p className="hint mt-4">
          {saved.type === 'TRANSFER_LINK'
            ? '카카오페이 송금 링크가 저장돼 있어요. 바꿀 때만 새 링크를 붙여 넣어 주세요.'
            : `저장된 받을 곳: ${saved.maskedValue}. 바꾸려면 아래에 다시 넣어 주세요.`}
        </p>
      ) : null}
      {type === 'TRANSFER_LINK' ? (
        <div className="mt-6">
          <Field
            label="카카오페이 송금 링크"
            value={link}
            onChange={changeLink}
            inputMode="url"
            autoComplete="off"
            placeholder="https://qr.kakaopay.com/"
            // 오류가 뜨면 도움말을 숨김: 막힌 "직접 열어 보기"를 열라는 말과 겹치지 않고, 확인 칸이 아래 단추에 가리지 않게
            hint={payLinkError ? undefined : '붙인 뒤 직접 열어 보세요. 내 이름이 안 나오면 계좌번호로 등록해 주세요.'}
            error={payLinkError}
          />
          {payLinkError ? (
            <button
              type="button"
              className="mt-1 min-h-[44px] text-[14px] font-semibold text-accent underline underline-offset-4"
              onClick={switchToAccount}
            >
              계좌번호로 바꾸기
            </button>
          ) : null}
          {hostBlocked ? (
            // 허용하지 않는 주소는 열어 보게 하지 않음(명세 5.2: 누를 수 없음)
            <button type="button" className="btn btn-line mt-4 h-11 text-[15px]" disabled>
              직접 열어 보기
              <IconOpen width={16} height={16} aria-hidden="true" />
            </button>
          ) : (
            <a
              className="btn btn-line mt-4 h-11 text-[15px]"
              href={linkValid ? link.trim() : '#'}
              target="_blank"
              rel="noopener noreferrer"
              onClick={onOpenLink}
            >
              직접 열어 보기
              <IconOpen width={16} height={16} aria-hidden="true" />
              <span className="sr-only">(새 탭으로 열림)</span>
            </a>
          )}
          <label className="check mt-3">
            <input type="checkbox" checked={checked} disabled={!opened} onChange={(e) => setChecked(e.target.checked)} />
            <span>내 이름이 받는 사람으로 나오는 것을 확인했어요</span>
          </label>
          {errors.linkChecked ? (
            <p className="error" role="alert">
              {errors.linkChecked}
            </p>
          ) : null}
        </div>
      ) : (
        <div className="mt-6 space-y-4">
          <div>
            <label className="label" htmlFor="bank">
              은행
            </label>
            <select
              id="bank"
              className={`field ${errors.bank ? 'bad' : ''}`}
              value={bankCode}
              onChange={(e) => setBankCode(e.target.value)}
              aria-invalid={errors.bank ? true : undefined}
            >
              <option value="">은행을 골라 주세요</option>
              {BANKS.map((b) => (
                <option key={b.code} value={b.code}>
                  {b.name}
                </option>
              ))}
            </select>
            {errors.bank ? (
              <p className="error" role="alert">
                {errors.bank}
              </p>
            ) : null}
          </div>
          <Field
            label="계좌번호"
            value={accountNumber}
            onChange={(v) => setAccountNumber(v.replace(/[^0-9-]/g, ''))}
            inputMode="numeric"
            autoComplete="off"
            hint="숫자와 -만 쓸 수 있어요."
            error={errors.accNo}
          />
          <Field
            label="받는 사람 이름"
            value={holderName}
            onChange={setHolderName}
            maxLength={20}
            autoComplete="off"
            hint="친구가 송금 앱에서 견줘 볼 이름이에요."
            error={errors.accName}
          />
        </div>
      )}
    </StepScreen>
  )
}
