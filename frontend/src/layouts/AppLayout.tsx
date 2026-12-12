import { Outlet } from 'react-router-dom'
import ToastProvider from '@/components/common/ToastProvider'

/**
 * 모든 화면의 바깥 틀. 모바일 웹 한 종류라 폭을 --size-screen으로 제한하고 가운데 정렬.
 * 창(sheet)과 짧은 알림은 이 틀 안에서 겹쳐 보이도록 relative로 둠.
 * 높이는 100dvh(카카오톡 안 브라우저 주소창 변화 대응, HL 6.1.2)
 */
export default function AppLayout() {
  return (
    <ToastProvider>
      <div className="relative mx-auto flex h-dvh w-full max-w-(--size-screen) flex-col overflow-hidden bg-paper min-[900px]:shadow-(--shadow-device)">
        <main className="flex min-h-0 flex-1 flex-col">
          <Outlet />
        </main>
      </div>
    </ToastProvider>
  )
}
