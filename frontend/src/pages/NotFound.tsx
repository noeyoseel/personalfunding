import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <section className="flex flex-1 flex-col items-center justify-center gap-4 p-6 text-center">
      <h1 className="text-[24px] leading-[1.35] font-bold tracking-tight">페이지를 찾을 수 없어요</h1>
      <p className="text-[15px] text-ink2">주소를 다시 확인해 주세요.</p>
      <Link to="/" className="min-h-11 px-2 text-[15px] font-semibold text-ink2 underline underline-offset-4">
        처음으로
      </Link>
    </section>
  )
}
