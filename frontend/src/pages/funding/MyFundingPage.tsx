import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import Field from '@/components/common/Field'
import GiftPhoto from '@/components/common/GiftPhoto'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Logo from '@/components/common/Logo'
import Screen from '@/components/common/Screen'
import Sheet from '@/components/common/Sheet'
import OwnerMenu from '@/components/owner/OwnerMenu'
import WithdrawSheet from '@/components/owner/WithdrawSheet'
import { LINKS, usableLink } from '@/config/links'
import { POLICY } from '@/config/policy'
import { ownerKey, useOwnerFunding, useReports } from '@/hooks/useOwner'
import { useToast } from '@/hooks/useToast'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import type { FundingOwnerResponse, ReportItem } from '@/types/funding'
import { errorMessage } from '@/utils/errors'
import { ddayLabel, formatDeadline, formatMoneyInput, toNumber, won } from '@/utils/format'
import { OVER_TEXT, ruleResultText, SHORT_TEXT } from '@/utils/rules'
import { useQueryClient } from '@tanstack/react-query'
import IconBell from '~icons/solar/bell-linear'
import IconBellBing from '~icons/solar/bell-bing-linear'
import IconGift from '~icons/solar/gift-linear'

type Dialog = null | 'done' | 'withdraw' | { kind: 'fix'; item: ReportItem } | { kind: 'deposit' }

const isEnded = (f: FundingOwnerResponse) => f.status === 'CLOSED_GOAL' || f.status === 'CLOSED_DEADLINE'

export default function MyFundingPage() {
  const navigate = useNavigate()
  const toast = useToast()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const fundingId = ownerStore.use().fundingId
  const ended = owner.data ? isEnded(owner.data) : false
  const reports = useReports(fundingId, ended)
  const [dialog, setDialog] = useState<Dialog>(null)
  const [busy, setBusy] = useState(false)
  const [dialogError, setDialogError] = useState('')
  const [amount, setAmount] = useState('')
  const [nickname, setNickname] = useState('')
  const [showUnconfirmed, setShowUnconfirmed] = useState(false)

  if (!fundingId) return <Navigate to="/start" replace />
  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError || !owner.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  const f = owner.data
  const goal = f.status === 'CLOSED_GOAL'
  const confirmed = Boolean(f.receiptConfirmedAt)
  const list = reports.data
  const active = list?.items.filter((i) => i.status === 'ACTIVE') ?? []
  const unconfirmed = list?.items.filter((i) => i.status === 'UNCONFIRMED') ?? []
  const correctable = Boolean(list?.correctable) && !confirmed
  const lastNickname = f.cheererNicknames.at(-1)
  const statusLabel = goal ? '다 모였어요' : ended ? '마감됐어요' : '내 펀딩'

  function close() {
    setDialog(null)
    setDialogError('')
    setAmount('')
    setNickname('')
  }

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
    await queryClient.invalidateQueries({ queryKey: ['owner-reports', fundingId] })
  }

  async function run(job: () => Promise<unknown>, after?: () => void) {
    setBusy(true)
    setDialogError('')
    try {
      await job()
      await refresh()
      after?.()
    } catch (e) {
      setDialogError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  // 목록 안 버튼용: 실패하면 안내를 띄우고 화면을 서버 값으로 다시 맞춤
  async function runInline(job: () => Promise<unknown>) {
    setBusy(true)
    try {
      await job()
    } catch (e) {
      toast(errorMessage(e))
    } finally {
      await refresh()
      setBusy(false)
    }
  }

  const fixTarget = typeof dialog === 'object' && dialog && dialog.kind === 'fix' ? dialog.item : null

  return (
    <Screen title="내 펀딩">
      <div className="scroll flex-1 pb-6">
        <div className="border-b border-line bg-white px-6 pt-6 pb-6">
          <div className="flex items-center justify-between">
            <Logo height={17} />
            <span className="-mr-3 flex items-center gap-1">
              <span className="text-[13px] font-semibold text-accent">{ddayLabel(f.deadlineAt, ended)}</span>
              <OwnerMenu />
            </span>
          </div>
          <div className="mt-6 flex items-center gap-4">
            <div className="grid h-20 w-20 shrink-0 place-items-center overflow-hidden rounded-l bg-soft">
              <GiftPhoto
                src={f.gift?.photoUrl}
                alt=""
                className="h-full w-full object-cover"
                fallback={<IconGift width={32} height={32} className="text-rosy" aria-hidden="true" />}
              />
            </div>
            <div>
              <p className="text-[13px] text-ink2">{statusLabel}</p>
              <h1 className="text-[20px] font-bold tracking-tight">{f.gift?.name}</h1>
              <p className="text-[13px] text-ink2">{formatDeadline(f.deadlineAt)}까지</p>
            </div>
          </div>
        </div>

        <div className="px-6 pt-6">
          {f.status === 'DRAFT' ? (
            <div className="notice mb-5">
              <p className="font-bold">아직 열지 않았어요</p>
              <p className="mt-1">마지막 확인에서 펀딩을 열면 친구들에게 링크를 보낼 수 있어요.</p>
              <div className="mt-3 w-44">
                <Button variant="line" className="h-11 text-[15px]" onClick={() => navigate('/new/review')}>
                  이어서 만들기
                </Button>
              </div>
            </div>
          ) : null}
          {f.status === 'PAUSED' ? (
            <div className="notice mb-5">
              <p className="font-bold">잠시 멈춘 펀딩이에요</p>
              <p className="mt-1">
                운영자가 확인하는 중이에요.
                {usableLink(LINKS.abuseContact) ? " 문의가 필요하면 메뉴의 '문의하기'로 알려 주세요." : ''}
              </p>
            </div>
          ) : null}

          <div className="rounded-xl2 bg-ink p-5 text-white">
            <p className="text-[13px] text-white/70">친구들이 알려 온 금액</p>
            <p className="mt-1 text-[28px] font-bold tracking-tight">{won(f.totalReported)}</p>
            <p className="mt-2 text-[13px] leading-relaxed text-white/70">
              친구가 "보냈어요"로 알려 준 금액의 합이에요. wishmoa는 실제 입금을 확인하지 않아요. 통장과 맞춰 봐 주세요.
            </p>
          </div>

          {!ended ? (
            <div>
              {lastNickname ? (
                <div className="mt-5 flex gap-3 rounded-l border border-peach bg-white p-4">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-soft">
                    <IconBellBing width={18} height={18} className="text-accent" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-[12px] font-semibold text-accent">새 알림 · 친구가 알려 왔어요</p>
                    <p className="mt-0.5 text-[15px] font-bold">{lastNickname} 님이 '보냈어요'를 눌렀어요</p>
                    <p className="mt-1 text-[13px] leading-relaxed text-ink2">
                      아직 입금 확인 전이에요. 통장에 들어왔는지는 직접 확인해 주세요.
                    </p>
                  </div>
                </div>
              ) : null}
              <p className="mt-7 flex items-center gap-1.5 text-[15px] font-bold">
                <IconBell width={18} height={18} className="text-accent" aria-hidden="true" />
                보냈다고 알려 온 친구
              </p>
              <ul className="card mt-3 divide-y divide-line text-[15px]">
                {f.cheererNicknames.length ? (
                  f.cheererNicknames.map((n, i) => (
                    <li key={`${n}-${i}`} className="flex items-center justify-between gap-3 px-5 py-4">
                      <span>{n}</span>
                      <span className="text-[12px] text-ink2">보냈다고 알림</span>
                    </li>
                  ))
                ) : (
                  <li className="px-5 py-4 text-ink2">아직 보탠 친구가 없어요. 단톡방에 알려 볼까요?</li>
                )}
              </ul>
              <p className="hint">친구별 금액은 펀딩이 끝난 뒤 통장과 맞춰 볼 때 보여요.</p>
              {f.rules ? (
                <div className="notice mt-5">
                  <p className="font-bold">미리 정한 기준</p>
                  <p className="mt-1">{SHORT_TEXT[f.rules.shortfallRule].mine}</p>
                  <p>{OVER_TEXT[f.rules.surplusRule].mine}</p>
                </div>
              ) : null}
            </div>
          ) : (
            <div>
              <div className="notice mt-5">
                <p className="font-bold">미리 정한 기준</p>
                <p className="mt-1">{ruleResultText(list?.rules ?? f.rules)}</p>
              </div>
              <p className="mt-7 flex items-center justify-between gap-2 text-[15px] font-bold">
                통장과 맞춰 보기
                <span
                  className={`inline-flex h-6 shrink-0 items-center rounded-full px-2.5 text-[12px] font-semibold ${
                    confirmed ? 'bg-ink text-white' : 'border border-peach bg-soft text-accent'
                  }`}
                >
                  {confirmed ? '입금 확인 끝' : '확인 전 · 친구가 알린 금액'}
                </span>
              </p>
              <p className="hint mt-1">
                친구가 알린 금액을 통장 입금과 견줘 보세요. 이 목록은 나만 봐요.
                {correctable && list?.correctionUntil ? ` ${formatDeadline(list.correctionUntil)}까지 고칠 수 있어요.` : ''}
              </p>
              {reports.isError ? (
                <LoadError message="알린 금액을 불러오지 못했어요." onRetry={() => reports.refetch()} />
              ) : (
                <ul className="card mt-3 divide-y divide-line text-[15px]">
                  {active.length ? (
                    active.map((item) => (
                      <li key={item.reportId} className="flex items-center justify-between gap-2 px-5 py-3">
                        <span className="flex min-w-0 items-center gap-2">
                          <span className="truncate">{item.nickname}</span>
                          {item.kind !== 'FRIEND' ? (
                            <span className="shrink-0 rounded-full bg-soft px-2 py-0.5 text-[11px] font-semibold text-accent">내가 더함</span>
                          ) : null}
                        </span>
                        <span className="flex shrink-0 items-center gap-1">
                          <span className="font-semibold">{won(item.amount)}</span>
                          {correctable ? (
                            <>
                              <button
                                type="button"
                                className="min-h-[44px] px-1.5 text-[13px] text-accent underline underline-offset-2"
                                onClick={() => {
                                  setAmount(item.amount.toLocaleString('ko-KR'))
                                  setDialog({ kind: 'fix', item })
                                }}
                              >
                                고치기
                              </button>
                              <button
                                type="button"
                                className="min-h-[44px] px-1.5 text-[13px] text-ink2 underline underline-offset-2"
                                disabled={busy}
                                onClick={() =>
                                  void runInline(() =>
                                    fundingService.createReportCorrection(fundingId, item.reportId, { type: 'UNCONFIRMED' }),
                                  )
                                }
                              >
                                확인 안 됨
                              </button>
                            </>
                          ) : null}
                        </span>
                      </li>
                    ))
                  ) : (
                    <li className="px-5 py-4 text-ink2">알려 온 친구가 없어요.</li>
                  )}
                </ul>
              )}
              {unconfirmed.length ? (
                <div className="mt-3">
                  <button
                    type="button"
                    className="flex min-h-[44px] w-full items-center justify-between rounded-l bg-soft px-4 text-[14px] font-semibold"
                    aria-expanded={showUnconfirmed}
                    onClick={() => setShowUnconfirmed((v) => !v)}
                  >
                    합계에서 빠진 신고 {unconfirmed.length}건<span aria-hidden="true">{showUnconfirmed ? '▲' : '▼'}</span>
                  </button>
                  {showUnconfirmed ? (
                    <ul className="card mt-2 divide-y divide-line text-[15px]">
                      {unconfirmed.map((item) => (
                        <li key={item.reportId} className="flex items-center justify-between gap-2 px-5 py-3">
                          <span className="flex items-center gap-2">
                            {item.nickname}
                            <span className="rounded-full bg-soft px-2 py-0.5 text-[11px] font-semibold text-accent">합계에서 빠짐</span>
                          </span>
                          <span className="flex items-center gap-1">
                            <span className="font-semibold">{won(item.amount)}</span>
                            {correctable ? (
                              <button
                                type="button"
                                className="min-h-[44px] px-1.5 text-[13px] text-accent underline underline-offset-2"
                                disabled={busy}
                                onClick={() =>
                                  void runInline(() =>
                                    fundingService.createReportCorrection(fundingId, item.reportId, { type: 'RESTORE' }),
                                  )
                                }
                              >
                                되돌리기
                              </button>
                            ) : null}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}
              {correctable ? (
                <div className="mt-2">
                  <Button variant="text" onClick={() => setDialog({ kind: 'deposit' })}>
                    + 입금 더하기
                  </Button>
                </div>
              ) : (
                <p className="hint">{confirmed ? '다 받았다고 확인했어요.' : '고칠 수 있는 기간이 지났어요. 읽기만 할 수 있어요.'}</p>
              )}
            </div>
          )}

          <div className="mt-8 border-t border-line pt-3">
            <button
              type="button"
              className="min-h-[44px] text-[13px] text-ink3 underline underline-offset-4"
              onClick={() => setDialog('withdraw')}
            >
              탈퇴하기
            </button>
          </div>
        </div>
      </div>

      <BottomBar className={!ended ? 'space-y-2' : ''}>
        {!ended ? (
          f.status === 'OPEN' ? (
            <Button variant="line" onClick={() => navigate('/funding/invite')}>
              초대 다시 알리기
            </Button>
          ) : null
        ) : confirmed ? (
          <Button onClick={() => navigate('/funding/closed')}>마무리 보기</Button>
        ) : (
          <Button onClick={() => setDialog('done')}>다 받았어요</Button>
        )}
      </BottomBar>

      <Sheet open={dialog === 'done'} modal title="다 받았어요를 누를까요?" onClose={close}>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-[15px] leading-relaxed text-ink2">
          <li>누른 뒤에는 고칠 수 없어요.</li>
          <li>받을 곳 정보(계좌번호, 송금 링크)를 바로 지워요.</li>
          {list?.unconfirmedCount ? <li>확인 안 됨 {list.unconfirmedCount}건이 합계에서 빠져요.</li> : null}
        </ul>
        {dialogError ? (
          <p className="error" role="alert">
            {dialogError}
          </p>
        ) : null}
        <div className="mt-6 space-y-2">
          <Button
            loading={busy}
            onClick={() =>
              void run(
                () => fundingService.confirmReceipt(fundingId),
                () => {
                  close()
                  toast('계좌 정보를 지웠어요')
                  navigate('/funding/closed')
                },
              )
            }
          >
            네
          </Button>
          <Button variant="text" onClick={close}>
            아니요
          </Button>
        </div>
      </Sheet>

      <Sheet open={fixTarget !== null} title={fixTarget ? `${fixTarget.nickname} 님 금액` : ''} onClose={close}>
        <div className="mt-4">
          <Field label="금액" money value={amount} onChange={(v) => setAmount(formatMoneyInput(v))} error={dialogError} />
        </div>
        <div className="mt-6 space-y-2">
          <Button
            loading={busy}
            disabled={!toNumber(amount)}
            onClick={() =>
              fixTarget &&
              void run(
                () => fundingService.createReportCorrection(fundingId, fixTarget.reportId, { type: 'AMOUNT_FIX', amount: toNumber(amount) }),
                close,
              )
            }
          >
            저장
          </Button>
          <Button variant="text" onClick={close}>
            취소
          </Button>
        </div>
      </Sheet>

      <Sheet open={typeof dialog === 'object' && dialog !== null && dialog.kind === 'deposit'} title="입금 더하기" onClose={close}>
        <div className="mt-4 space-y-4">
          <Field
            label="별명"
            value={nickname}
            onChange={setNickname}
            maxLength={POLICY.nicknameMax}
            hint="실명이 아니어도 돼요. 통장에 찍힌 이름 대신 알아볼 별명을 써 주세요."
          />
          <Field label="금액" money value={amount} onChange={(v) => setAmount(formatMoneyInput(v))} error={dialogError} />
        </div>
        <div className="mt-6 space-y-2">
          <Button
            loading={busy}
            disabled={!nickname.trim() || !toNumber(amount)}
            onClick={() =>
              void run(() => fundingService.createManualDeposit(fundingId, { nickname: nickname.trim(), amount: toNumber(amount) }), close)
            }
          >
            더하기
          </Button>
          <Button variant="text" onClick={close}>
            취소
          </Button>
        </div>
      </Sheet>

      <WithdrawSheet open={dialog === 'withdraw'} onClose={close} />
    </Screen>
  )
}
