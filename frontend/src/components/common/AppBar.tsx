import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import IconBack from '~icons/solar/alt-arrow-left-linear'

interface AppBarProps {
  /** 단계 표시(1 ~ 7). 없으면 비움 */
  step?: number
  /** 뒤로 갈 곳. 없으면 이전 화면 */
  backTo?: string
  /** 오른쪽 칸(주인공 화면의 메뉴 등). 없으면 빈 칸. 친구 화면은 넘기지 않음 */
  right?: ReactNode
}

/** 위쪽 막대: 뒤로 · 단계 */
export default function AppBar({ step, backTo, right }: AppBarProps) {
  const navigate = useNavigate()
  return (
    <div className="flex h-14 shrink-0 items-center justify-between px-3 pt-[env(safe-area-inset-top)]">
      <button
        type="button"
        className="grid h-11 w-11 place-items-center rounded-m"
        aria-label="뒤로"
        onClick={() => (backTo ? navigate(backTo) : navigate(-1))}
      >
        <IconBack width={24} height={24} aria-hidden="true" />
      </button>
      {step ? <span className="font-en text-[14px] font-semibold text-ink2">{step} / 7</span> : <span />}
      {right ?? <span className="w-11" />}
    </div>
  )
}
