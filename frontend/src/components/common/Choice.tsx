import type { ReactNode } from 'react'

interface ChoiceProps {
  checked: boolean
  onSelect: () => void
  children: ReactNode
}

/** 하나 고르기 버튼(줄 전체가 눌림). role=radio 로 읽힘 */
export default function Choice({ checked, onSelect, children }: ChoiceProps) {
  return (
    <button type="button" role="radio" aria-checked={checked} className={`option ${checked ? 'on' : ''}`} onClick={onSelect}>
      <span className="radio" aria-hidden="true" />
      <span className="text-[15px]">{children}</span>
    </button>
  )
}
