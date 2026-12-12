import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import AppBar from '@/components/common/AppBar'
import BottomBar from '@/components/common/BottomBar'
import Button from '@/components/common/Button'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import Screen from '@/components/common/Screen'
import { useInviteToken } from '@/hooks/useInviteToken'
import { useInvitationReceiver, useInvitationSummary } from '@/hooks/useInvitation'
import { useToast } from '@/hooks/useToast'
import { getErrorCode } from '@/services/api'
import { inviteSession } from '@/store'
import { won } from '@/utils/format'
import { checkTransferLink } from '@/utils/link'
import { copyText } from '@/utils/share'
import { useQueryClient } from '@tanstack/react-query'
import IconCopy from '~icons/solar/copy-linear'
import IconDanger from '~icons/solar/danger-circle-linear'
import IconOpen from '~icons/solar/arrow-right-up-linear'

/** 프로토타입 문구 그대로(참여 인원이 다 찼을 때) */
const PARTICIPANT_LIMIT_MESSAGE = '참여 인원이 다 찼어요. 마음만으로도 고마워요.'

export default function BeforeSendPage() {
  const navigate = useNavigate()
  const toast = useToast()
  const queryClient = useQueryClient()
  const token = useInviteToken()
  const summary = useInvitationSummary(token)
  const receiver = useInvitationReceiver(token)
  const planned = inviteSession.use().planned
  const [leaving, setLeaving] = useState(false)
  // 참여 인원이 다 찼으면 받을 곳은 오지 않음: 17화면에 머물며 안내 토스트만 보여 줌(프로토타입 동작)
  const full = receiver.isError && getErrorCode(receiver.error) === 'PARTICIPANT_LIMIT'
  const toldFull = useRef(false)
  useEffect(() => {
    if (full && !toldFull.current) {
      toldFull.current = true
      toast(PARTICIPANT_LIMIT_MESSAGE)
    }
  }, [full, toast])

  // 받을 곳은 화면을 떠날 때 메모리에서도 지움(NFR-09). 화면이 닫히면 캐시는 gcTime 0으로 바로 버려짐.
  // 송금 앱에서 돌아왔을 때(뒤로 가기 캐시 복원) 버튼이 계속 돌지 않도록 pageshow에서 되돌림
  useEffect(() => {
    const wipe = () => queryClient.removeQueries({ queryKey: ['invitation-receiver'] })
    // 송금 앱을 다녀왔으면(나갈 때 표시를 남김) 프로토타입처럼 "보냈어요 알리기"로 이어 줌
    const restore = () => {
      setLeaving(false)
      if (!inviteSession.get().leftForRemit) return
      inviteSession.update({ leftForRemit: false })
      navigate('/invite/report', { replace: true })
    }
    restore()
    window.addEventListener('pagehide', wipe)
    window.addEventListener('pageshow', restore)
    return () => {
      window.removeEventListener('pagehide', wipe)
      window.removeEventListener('pageshow', restore)
    }
  }, [queryClient, navigate])

  if (!token || !planned) return <Navigate to={token ? '/invite/amount' : '/invite/status?kind=notfound'} replace />
  if (receiver.isError && !full) {
    const code = getErrorCode(receiver.error)
    if (code === 'FUNDING_CLOSED' || code === 'DEADLINE_PASSED' || code === 'FUNDING_NOT_OPEN') return <Navigate to="/invite/status?kind=closed" replace />
    if (code === 'FUNDING_UNAVAILABLE' || code === 'FUNDING_NOT_FOUND') return <Navigate to="/invite/status?kind=notfound" replace />
    return <LoadError message="받을 곳을 불러오지 못했어요." onRetry={() => receiver.refetch()} />
  }
  if (receiver.isLoading || summary.isLoading || (!receiver.data && !full)) return <ScreenSkeleton />

  const r = receiver.data
  const host = summary.data?.ownerNickname ?? '주인공'
  const isAccount = r?.type === 'BANK_ACCOUNT'
  // 카카오페이 송금 링크면 이름을 밝혀 안내(D-12). 그 전에 저장된 다른 링크는 다시 검사하지 않으므로 일반 문구
  const isKakaoPay = !isAccount && Boolean(r?.transferLink) && checkTransferLink(r?.transferLink ?? '') === 'OK'

  /** 송금 앱으로 나감: window.open 대신 이 탭에서 이동(카카오톡 안 브라우저 대응). 돌아오면 "보냈어요"로 이어짐 */
  function sendByLink() {
    if (full) {
      toast(PARTICIPANT_LIMIT_MESSAGE)
      return
    }
    if (!r?.transferLink) return
    setLeaving(true)
    inviteSession.update({ pendingRemit: true, leftForRemit: true })
    window.location.href = r.transferLink
  }

  async function copyAccount() {
    inviteSession.update({ pendingRemit: true })
    toast((await copyText(r?.accountNumber ?? '')) ? '계좌번호를 복사했어요' : '복사하지 못했어요. 번호를 직접 눌러 복사해 주세요.')
  }

  return (
    <Screen title="보내기 전 확인">
      <AppBar backTo="/invite/amount" />
      <div className="scroll flex-1 px-5 pt-4 pb-6">
        <h2 className="title">
          {won(planned)}을
          <br />
          {host} 님에게 직접 보내요
        </h2>
        {isAccount ? (
          <div className="card mt-6 p-5">
            <p className="text-[17px] font-bold">
              {r?.bankName} {r?.accountNumber}
            </p>
            <p className="mt-1 text-[14px]">
              받는 사람 <span className="font-semibold">{r?.holderName}</span>
            </p>
            {r?.holderNameNoticeCode === 'OWNER_ENTERED_NAME' ? <p className="text-[13px] text-ink2">주인공이 직접 쓴 이름이에요.</p> : null}
            <button type="button" className="btn btn-line mt-4 h-11 text-[15px]" onClick={() => void copyAccount()}>
              <IconCopy width={16} height={16} aria-hidden="true" />
              계좌번호 복사
            </button>
          </div>
        ) : null}
        <div className="mt-6 rounded-l border border-peach bg-soft p-4">
          <p className="flex items-center gap-1.5 text-[15px] font-bold">
            <IconDanger width={20} height={20} className="text-accent" aria-hidden="true" />
            보내기 전에 꼭 확인
          </p>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-[14px] leading-relaxed">
            <li>송금 앱에 나온 받는 분 이름이 생일 친구의 실제 이름과 같은지 확인해 주세요.</li>
            <li>평소와 다른 계좌이거나 이름이 다르면 보내기 전에 단톡방이나 전화로 본인에게 직접 물어봐 주세요.</li>
            <li>주인공 통장에는 보낸 사람 이름과 금액이 찍혀요.</li>
          </ul>
        </div>
        <p className="hint mt-5">돈은 wishmoa를 거치지 않고 주인공에게 바로 가요. 그래서 wishmoa가 돈을 돌려드릴 수 없어요.</p>
      </div>
      <BottomBar narrow>
        {isAccount ? (
          <Button
            onClick={() => {
              inviteSession.update({ pendingRemit: true })
              navigate('/invite/report')
            }}
          >
            보냈으면 알려 주세요
          </Button>
        ) : (
          <Button loading={leaving} onClick={sendByLink}>
            {isKakaoPay ? '카카오페이로 보내기' : '송금 앱으로 보내기'}
            <IconOpen width={18} height={18} aria-hidden="true" />
          </Button>
        )}
      </BottomBar>
    </Screen>
  )
}
