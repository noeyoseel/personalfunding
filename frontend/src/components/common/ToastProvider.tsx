import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { ToastContext, type ShowToast } from '@/hooks/useToast'

/** 짧은 알림(2.2초). 중요한 내용은 짧은 알림으로만 알리지 않음(UIUX 8.5) */
export default function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState('')
  const timer = useRef<number | undefined>(undefined)

  const show = useCallback<ShowToast>((next) => {
    setMessage(next)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setMessage(''), 2200)
  }, [])

  useEffect(() => () => window.clearTimeout(timer.current), [])

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div role="status" aria-live="polite" className="contents">
        {message ? <div className="toast">{message}</div> : null}
      </div>
    </ToastContext.Provider>
  )
}
