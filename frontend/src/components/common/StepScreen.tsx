import type { ReactNode } from 'react'
import { useFromReview } from '@/hooks/useFromReview'
import AppBar from './AppBar'
import BottomBar from './BottomBar'
import Button from './Button'
import Screen from './Screen'

interface StepScreenProps {
  title: string
  step: number
  children: ReactNode
  onNext: () => void
  nextDisabled?: boolean
  loading?: boolean
  /** 저장 실패 등 화면 아래 오류 문구 */
  error?: string
}

/** 펀딩 만들기 1 ~ 7단계 공통 틀: 위쪽 막대 + 내용 + 아래 주 버튼. 고치기로 들어오면 주 버튼이 "확인으로 돌아가기" */
export default function StepScreen({ title, step, children, onNext, nextDisabled, loading, error }: StepScreenProps) {
  const fromReview = useFromReview()
  return (
    <Screen title={title}>
      <AppBar step={step} />
      <div className="scroll flex-1 px-6 pt-4 pb-6">{children}</div>
      <BottomBar>
        {error ? (
          <p className="error mb-3 text-center" role="alert">
            {error}
          </p>
        ) : null}
        <Button onClick={onNext} disabled={nextDisabled} loading={loading}>
          {fromReview ? '확인으로 돌아가기' : '다음'}
        </Button>
      </BottomBar>
    </Screen>
  )
}
