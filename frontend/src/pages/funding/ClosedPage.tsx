import { Navigate, useNavigate } from 'react-router-dom'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Screen from '@/components/common/Screen'
import OwnerMenu from '@/components/owner/OwnerMenu'
import { LINKS, usableLink } from '@/config/links'
import { useOwnerFunding, useReports } from '@/hooks/useOwner'
import { ownerStore } from '@/store'
import { won } from '@/utils/format'
import { ruleResultText } from '@/utils/rules'
import IconCheck from '~icons/solar/check-circle-bold'
import IconOpen from '~icons/solar/arrow-right-up-linear'

export default function ClosedPage() {
  const navigate = useNavigate()
  const owner = useOwnerFunding()
  const fundingId = ownerStore.use().fundingId
  const reports = useReports(fundingId, true)

  if (!fundingId) return <Navigate to="/funding" replace />
  if (owner.isLoading || reports.isLoading) return <ScreenSkeleton />
  if (owner.isError || !owner.data) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />
  // "다 받았어요"를 누르기 전에는 마무리 화면이 없음
  if (!owner.data.receiptConfirmedAt) return <Navigate to="/funding" replace />

  const f = owner.data
  const friends = reports.data?.items.filter((i) => i.status === 'ACTIVE' && i.kind === 'FRIEND').length ?? f.cheerCount
  const goal = f.status === 'CLOSED_GOAL'
  // 주인공 사후 설문(D-10). 주소가 없거나 임시 주소면 안내와 단추를 함께 숨김
  const survey = usableLink(LINKS.ownerSurvey)

  return (
    <Screen title="마무리">
      <div className="scroll flex-1 px-6 pt-8 pb-6">
        <div className="-mt-3 -mr-3 flex items-center justify-between gap-2">
          <p className="text-[14px] font-medium text-accent">{goal ? '다 모였어요' : '마감됐어요'}</p>
          <OwnerMenu />
        </div>
        <h1 className="title mt-2">받기를 마무리했어요</h1>
        <p className="sub">
          친구들이 알린 '보냈어요'를 통장 입금과 맞춰 보고, 다 받았다고 확인했어요. 받을 곳 정보(계좌번호, 송금 링크)는 지웠어요.
        </p>
        <p className="mt-4 inline-flex h-7 items-center gap-1.5 rounded-full bg-ink px-3 text-[13px] font-semibold text-white">
          <IconCheck width={16} height={16} aria-hidden="true" />
          입금 확인 끝 · 주인공이 확인함
        </p>
        <div className="card mt-8 p-5">
          <div className="flex justify-between text-[15px]">
            <span className="text-ink2">알려 온 금액</span>
            <span className="font-bold">{won(f.totalReported)}</span>
          </div>
          <div className="mt-3 flex justify-between text-[15px]">
            <span className="text-ink2">함께한 친구</span>
            <span className="font-bold">{friends}명</span>
          </div>
        </div>
        <div className="notice mt-4">
          <p className="font-bold">미리 정한 기준</p>
          <p className="mt-1">{ruleResultText(reports.data?.rules ?? f.rules)}</p>
        </div>
        {survey ? (
          <div className="mt-6">
            <p className="text-[14px] leading-relaxed text-ink2">원하는 선물을 받았는지 알려 주세요. wishmoa를 더 낫게 만드는 데 써요.</p>
            <a href={survey} target="_blank" rel="noopener noreferrer" className="btn btn-line mt-3 h-11 text-[15px]">
              짧은 설문 하기
              <IconOpen width={16} height={16} aria-hidden="true" />
              <span className="sr-only">(새 창으로 열림)</span>
            </a>
          </div>
        ) : null}
        <p className="hint mt-4">선물을 샀다면 친구들에게 고마운 마음을 전해 보세요.</p>
      </div>
      <BottomBar>
        <Button onClick={() => navigate('/funding/card')}>고마움 카드 만들기</Button>
      </BottomBar>
    </Screen>
  )
}
