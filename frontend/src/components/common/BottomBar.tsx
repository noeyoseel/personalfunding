import type { ReactNode } from 'react'

interface BottomBarProps {
  children: ReactNode
  className?: string
  /** 친구 화면은 좌우 여백이 20px(주인공 화면은 24px) */
  narrow?: boolean
}

/** 아래 고정 버튼 자리. 휴대폰 아래 홈 막대에 가리지 않게 여백을 둠 */
export default function BottomBar({ children, className = '', narrow = false }: BottomBarProps) {
  return <div className={`${narrow ? 'px-5' : 'px-6'} pt-2 pb-[max(2rem,env(safe-area-inset-bottom))] ${className}`}>{children}</div>
}
