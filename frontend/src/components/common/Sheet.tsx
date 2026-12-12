import { useEffect, useRef, type ReactNode } from 'react'

interface SheetProps {
  open: boolean
  title: string
  onClose: () => void
  /** true면 바깥을 눌러도 닫히지 않음(확인 창: 실수 막기, UIUX 8.5) */
  modal?: boolean
  children: ReactNode
}

/** 아래에서 올라오는 창. Esc로 닫고, 열리면 안쪽으로 포커스를 옮기고, 닫히면 원래 자리로 돌려놓음 */
export default function Sheet({ open, title, onClose, modal = false, children }: SheetProps) {
  const panel = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const opener = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('button, input, [tabindex]')?.focus()
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
      if (event.key === 'Tab' && panel.current) {
        const items = panel.current.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled]), a[href]')
        if (items.length === 0) return
        const first = items[0]
        const last = items[items.length - 1]
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault()
          last.focus()
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault()
          first.focus()
        }
      }
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      opener?.focus?.()
    }
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="absolute inset-0 z-30" role="dialog" aria-modal="true" aria-label={title}>
      <div className="sheet-dim" onClick={modal ? undefined : onClose} />
      <div className="sheet" ref={panel}>
        <div className="mx-auto mb-5 h-1 w-10 rounded-full bg-line" />
        <h3 className="text-[20px] font-bold tracking-tight">{title}</h3>
        {children}
      </div>
    </div>
  )
}
