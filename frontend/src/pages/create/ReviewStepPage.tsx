import { useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import AppBar from '@/components/common/AppBar'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Screen from '@/components/common/Screen'
import Sheet from '@/components/common/Sheet'
import { ownerKey, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService, getErrorCode } from '@/services/api'
import { ownerStore } from '@/store'
import type { FundingItem } from '@/types/funding'
import { errorMessage } from '@/utils/errors'
import { formatDate, formatDeadline, man, won } from '@/utils/format'
import { OVER_TEXT, SHORT_TEXT } from '@/utils/rules'
import { useQueryClient } from '@tanstack/react-query'

const ITEM_PATH: Record<FundingItem, string> = {
  GIFT: '/new/gift',
  TARGET: '/new/target',
  RECEIVER: '/new/receiver',
  RULES: '/new/rules',
  DEADLINE: '/new/deadline',
}

type Block = 'ACTIVE_FUNDING_EXISTS' | 'YEARLY_LIMIT' | null

interface RowProps {
  label: string
  missing: boolean
  editTo: FundingItem
  children: ReactNode
}

function Row({ label, missing, editTo, children }: RowProps) {
  const navigate = useNavigate()
  return (
    <div className="flex justify-between gap-3 px-5 py-4">
      <dt className="shrink-0 text-ink2">{label}</dt>
      <dd className="text-right">
        {missing ? <span className="block font-semibold text-err">비어 있어요</span> : children}
        <button
          type="button"
          className="min-h-[32px] text-[13px] text-accent underline underline-offset-2"
          onClick={() => navigate(`${ITEM_PATH[editTo]}?from=review`)}
        >
          {missing ? '채우러 가기' : '고치기'}
        </button>
      </dd>
    </div>
  )
}

export default function ReviewStepPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const [agree, setAgree] = useState(false)
  const [opening, setOpening] = useState(false)
  const [error, setError] = useState('')
  const [block, setBlock] = useState<Block>(null)
  // 두 번 눌러도 1건만 열리도록 같은 열기 요청에는 같은 키를 씀
  const idempotencyKey = useRef(crypto.randomUUID())

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError || !owner.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  const f = owner.data
  const missingSet = new Set<FundingItem>(f.missingItems ?? [])
  const missing = (item: FundingItem) => missingSet.has(item)
  const hasMissing = missingSet.size > 0

  async function open() {
    setError('')
    const fundingId = ownerStore.get().fundingId
    if (!fundingId) return
    setOpening(true)
    try {
      await fundingService.openFunding(fundingId, { ruleAcknowledged: true }, idempotencyKey.current)
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate('/funding/invite', { replace: true })
    } catch (e) {
      const code = getErrorCode(e)
      if (code === 'ACTIVE_FUNDING_EXISTS' || code === 'YEARLY_LIMIT') setBlock(code)
      else setError(errorMessage(e))
    } finally {
      setOpening(false)
    }
  }

  const giftMeta = [f.gift?.price ? won(f.gift.price) : '', f.gift?.photoKey ? '사진 1장' : '', f.gift?.shopUrl ? '쇼핑몰 주소' : '']
    .filter(Boolean)
    .join(' · ')
  const perPerson = f.perPersonAmount ?? 0

  return (
    <Screen title="마지막 확인">
      <AppBar step={7} />
      <div className="scroll flex-1 px-6 pt-4 pb-6">
        <h2 className="title">이대로 펀딩을 열까요?</h2>
        <dl className="card mt-6 divide-y divide-line text-[15px]">
          <Row label="선물" missing={missing('GIFT')} editTo="GIFT">
            <span className="block font-semibold">{f.gift?.name}</span>
            <span className="block text-[13px] text-ink2">{giftMeta}</span>
          </Row>
          <Row label="목표 금액" missing={missing('TARGET')} editTo="TARGET">
            <span className="block font-semibold">{won(f.targetAmount)}</span>
          </Row>
          <div className="flex justify-between gap-3 px-5 py-4">
            <dt className="shrink-0 text-ink2">함께할 친구</dt>
            <dd className="text-right">
              <span className="block font-semibold">
                {f.expectedFriendCount ? `${f.expectedFriendCount}명 · 1인 약 ${man(perPerson)} 원` : '정하지 않았어요'}
              </span>
              <button
                type="button"
                className="min-h-[32px] text-[13px] text-accent underline underline-offset-2"
                onClick={() => navigate('/new/people?from=review')}
              >
                고치기
              </button>
            </dd>
          </div>
          <Row label="받을 곳" missing={missing('RECEIVER')} editTo="RECEIVER">
            <span className="block font-semibold">
              {f.receiver?.type === 'TRANSFER_LINK' ? '카카오페이 송금 링크 (확인함)' : `계좌번호 · ${f.receiver?.maskedValue ?? ''}`}
            </span>
          </Row>
          <Row label="기준" missing={missing('RULES')} editTo="RULES">
            <span className="block font-semibold">{f.rules ? SHORT_TEXT[f.rules.shortfallRule].mine : ''}</span>
            <span className="block font-semibold">{f.rules ? OVER_TEXT[f.rules.surplusRule].mine : ''}</span>
          </Row>
          <Row label="마감" missing={missing('DEADLINE')} editTo="DEADLINE">
            <span className="block font-semibold">{formatDeadline(f.deadlineAt)}</span>
            <span className="block text-[13px] text-ink2">생일 {formatDate(f.birthday)}</span>
          </Row>
        </dl>
        <div className="mt-4 grid grid-cols-2 gap-2 text-[14px]">
          <div className="rounded-l border border-line bg-white p-4">
            <p className="font-bold">친구에게 보여요</p>
            <ul className="mt-2 space-y-1 text-ink2">
              <li>선물과 마감</li>
              <li>추천 금액</li>
              <li>모자랄 때, 남을 때</li>
              <li>받을 곳 (보태기를 누른 뒤)</li>
            </ul>
          </div>
          <div className="rounded-l border border-peach bg-soft p-4">
            <p className="font-bold">친구에게 안 보여요</p>
            <ul className="mt-2 space-y-1 text-ink2">
              <li>선물 가격</li>
              <li>목표 금액</li>
              <li>한 사람 몫</li>
              <li>친구별 금액</li>
            </ul>
          </div>
        </div>
        <p className="hint mt-4">연 뒤에는 선물 정보와 목표 금액을 고칠 수 없어요.</p>
        <label className="check mt-2">
          <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
          <span>고른 기준은 내가 직접 지켜요. wishmoa는 돈을 맡지 않아요.</span>
        </label>
        {error ? (
          <p className="error" role="alert">
            {error}
          </p>
        ) : null}
        {hasMissing ? (
          <p className="error" role="alert">
            비어 있는 내용을 채워야 펀딩을 열 수 있어요.
          </p>
        ) : null}
      </div>
      <BottomBar>
        {!agree && !hasMissing ? (
          <p className="mb-2 text-center text-[13px] text-ink2" id="open-reason">
            맨 아래 확인 칸에 체크하면 열 수 있어요.
          </p>
        ) : null}
        <Button loading={opening} disabled={!agree || hasMissing} onClick={open}>
          {opening ? '여는 중' : '펀딩 열기'}
        </Button>
      </BottomBar>

      <Sheet open={block !== null} modal title={block === 'YEARLY_LIMIT' ? '생일 펀딩은 1년에 1번 열 수 있어요' : '이미 진행 중인 펀딩이 있어요'} onClose={() => setBlock(null)}>
        <p className="mt-2 text-[15px] text-ink2">
          {block === 'YEARLY_LIMIT' ? '올해는 이미 펀딩을 열었어요. 내년 생일에 다시 만나요.' : '진행 중인 펀딩이 끝난 뒤에 새로 열 수 있어요.'}
        </p>
        <div className="mt-6">
          <Button
            onClick={() => {
              setBlock(null)
              if (block === 'ACTIVE_FUNDING_EXISTS') navigate('/funding')
            }}
          >
            {block === 'ACTIVE_FUNDING_EXISTS' ? '내 펀딩 보기' : '확인'}
          </Button>
        </div>
      </Sheet>
    </Screen>
  )
}
