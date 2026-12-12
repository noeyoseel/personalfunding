import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import Button from '@/components/common/Button'
import Sheet from '@/components/common/Sheet'
import { memberService } from '@/services/api'
import { tokenStore } from '@/store'
import { errorMessage } from '@/utils/errors'

/** 탈퇴 확인 창(내 펀딩 화면 · 메뉴가 함께 씀, D-09). 204 → 토큰 · 화면 캐시 지움 → 로그인 화면 */
export default function WithdrawSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  function close() {
    setError('')
    onClose()
  }

  async function withdraw() {
    setBusy(true)
    setError('')
    try {
      await memberService.withdrawMember()
      tokenStore.clear()
      queryClient.clear()
      navigate('/', { replace: true })
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Sheet open={open} modal title="탈퇴할까요?" onClose={close}>
      <ul className="mt-3 list-disc space-y-1 pl-5 text-[15px] leading-relaxed text-ink2">
        <li>내 펀딩과 올린 사진을 바로 지워요.</li>
        <li>한 번 지우면 되돌릴 수 없어요.</li>
      </ul>
      {error ? (
        <p className="error" role="alert">
          {error}
        </p>
      ) : null}
      <div className="mt-6 space-y-2">
        <Button variant="dark" loading={busy} onClick={() => void withdraw()}>
          탈퇴하기
        </Button>
        {/* 되돌릴 수 없는 동작이라 "아니요"도 누르기 쉬운 44px 테두리 단추로 둠(담당자 결정 2026-12-12, verify-sp-4 4장 #2) */}
        <Button variant="line" className="h-11 text-[15px]" onClick={close}>
          아니요
        </Button>
      </div>
    </Sheet>
  )
}
