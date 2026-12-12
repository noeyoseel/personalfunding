import type { ButtonHTMLAttributes, ReactNode } from 'react'

type Variant = 'primary' | 'dark' | 'line' | 'kakao' | 'text'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  /** 처리 중이면 작은 돌림 표시를 보이고 다시 눌리지 않음 */
  loading?: boolean
  children: ReactNode
}

const CLASS: Record<Variant, string> = {
  primary: 'btn btn-primary',
  dark: 'btn btn-dark',
  line: 'btn btn-line',
  kakao: 'btn btn-kakao',
  text: 'btn-text w-full',
}

export default function Button({ variant = 'primary', loading = false, className = '', disabled, children, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      {...rest}
      className={`${CLASS[variant]} ${className}`}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
    >
      {loading ? <span className="spinner" aria-hidden="true" /> : null}
      {children}
    </button>
  )
}
