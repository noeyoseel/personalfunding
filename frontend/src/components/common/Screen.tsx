import { useEffect, useRef, type ReactNode } from 'react'

interface ScreenProps {
  /** 문서 제목(SPA 화면 전환 시 바뀜, HL 6.3.2) */
  title: string
  className?: string
  children: ReactNode
}

/** 화면 한 장의 바깥 틀. 화면이 바뀌면 제목을 바꾸고 첫 제목으로 포커스를 옮김(화면 읽기 프로그램용) */
export default function Screen({ title, className = '', children }: ScreenProps) {
  const ref = useRef<HTMLElement>(null)

  useEffect(() => {
    document.title = `${title} · wishmoa`
    const heading = ref.current?.querySelector<HTMLElement>('h1, h2')
    if (heading) {
      heading.setAttribute('tabindex', '-1')
      heading.focus({ preventScroll: true })
    }
  }, [title])

  return (
    <section ref={ref} className={`screen-enter flex min-h-0 flex-1 flex-col ${className}`}>
      {children}
    </section>
  )
}
