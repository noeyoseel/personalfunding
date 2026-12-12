import Button from './Button'

/** 화면 불러오는 중: 회색 뼈대 */
export function ScreenSkeleton() {
  return (
    <div className="flex flex-1 flex-col gap-4 px-6 pt-20" role="status" aria-busy="true" aria-label="불러오는 중">
      <div className="skeleton h-8 w-2/3" />
      <div className="skeleton h-24 w-full" />
      <div className="skeleton h-24 w-full" />
    </div>
  )
}

/** 불러오기에 실패했을 때: 다시 시도 */
export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-4 px-6 text-center" role="alert">
      <p className="text-[16px] text-ink2">{message}</p>
      <div className="w-40">
        <Button variant="line" onClick={onRetry}>
          다시 시도
        </Button>
      </div>
    </div>
  )
}
