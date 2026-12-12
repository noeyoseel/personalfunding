import { useEffect, useRef } from 'react'

/** 서버 값이 처음 도착했을 때 한 번만 화면 입력값을 채움(이후 입력은 덮어쓰지 않음) */
export function useInitOnce<T>(data: T | undefined, init: (data: T) => void): void {
  const done = useRef(false)
  useEffect(() => {
    if (data !== undefined && !done.current) {
      done.current = true
      init(data)
    }
    // init은 매 렌더 새로 만들어져도 한 번만 부르면 되므로 의존성에서 뺌
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data])
}
