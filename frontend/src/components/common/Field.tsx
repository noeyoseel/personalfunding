import { useId, type InputHTMLAttributes, type ReactNode } from 'react'
import { formatMoneyInput } from '@/utils/format'

interface FieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'onChange' | 'value'> {
  label: string
  value: string
  /** 두 번째 값은 사용자가 친 원래 글자(금액 칸에서 '0'처럼 서식이 지우는 입력을 알아채는 데 씀) */
  onChange: (value: string, raw: string) => void
  hint?: ReactNode
  error?: string
  /** 금액 칸: 숫자만 받고 세 자리 쉼표 · 오른쪽에 "원" */
  money?: boolean
  /** 칸 오른쪽 아래 덧붙이는 글(예: 글자 수) */
  hintRight?: ReactNode
}

/** 이름표 + 입력 칸 + 안내 + 오류 문구. 오류는 색만으로 알리지 않고 글로도 알림 */
export default function Field({ label, value, onChange, hint, error, money = false, hintRight, className = '', ...rest }: FieldProps) {
  const id = useId()
  const describedBy = [error ? `${id}-err` : '', hint ? `${id}-hint` : ''].filter(Boolean).join(' ') || undefined
  const input = (
    <input
      id={id}
      {...rest}
      value={value}
      onChange={(e) => onChange(money ? formatMoneyInput(e.target.value) : e.target.value, e.target.value)}
      inputMode={money ? 'numeric' : rest.inputMode}
      className={`field ${money ? 'pr-10 text-right font-semibold' : ''} ${error ? 'bad' : ''} ${className}`}
      aria-invalid={error ? true : undefined}
      aria-describedby={describedBy}
    />
  )
  return (
    <div>
      <label className="label" htmlFor={id}>
        {label}
      </label>
      {money ? (
        <div className="relative">
          {input}
          <span className="absolute top-1/2 right-4 -translate-y-1/2 text-ink2" aria-hidden="true">
            원
          </span>
        </div>
      ) : (
        input
      )}
      {hint || hintRight ? (
        <div className="flex justify-between">
          <p id={`${id}-hint`} className="hint">
            {hint}
          </p>
          {hintRight ? <p className="hint">{hintRight}</p> : null}
        </div>
      ) : null}
      {error ? (
        <p id={`${id}-err`} className="error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}
