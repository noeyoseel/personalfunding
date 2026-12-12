import { Navigate, Outlet } from 'react-router-dom'
import { useIsLoggedIn } from '@/store'

/** 주인공 화면 보호: 로그인 토큰이 없으면 로그인 화면(/)으로 보냄 */
export default function AuthGuard() {
  const isLoggedIn = useIsLoggedIn()
  return isLoggedIn ? <Outlet /> : <Navigate to="/" replace />
}
