import type { ComponentType } from 'react'
import { createBrowserRouter, RouterProvider, type RouteObject } from 'react-router-dom'
import AppLayout from '@/layouts/AppLayout'
import NotFound from '@/pages/NotFound'
import AuthGuard from './AuthGuard'

/** 화면별 코드 분할(React.lazy와 같은 효과). 초대 경로 첫 JS 150KB(gzip) 예산을 지키기 위함 */
function page(load: () => Promise<{ default: ComponentType }>): Pick<RouteObject, 'lazy'> {
  return { lazy: async () => ({ Component: (await load()).default }) }
}

/** 경로는 dev-plan 5.2 페이지 목록 기준(제안값) */
const routes: RouteObject[] = [
  {
    element: <AppLayout />,
    HydrateFallback: () => null, // 첫 화면 코드를 받는 동안 빈 화면(경고 방지)
    children: [
      // 로그인 전
      { index: true, ...page(() => import('@/pages/auth/LoginPage')) },
      { path: 'auth/kakao/callback', ...page(() => import('@/pages/auth/KakaoCallbackPage')) },

      // 주인공 화면(로그인 필요)
      {
        element: <AuthGuard />,
        children: [
          { path: 'start', ...page(() => import('@/pages/create/StartPage')) },
          { path: 'new/gift', ...page(() => import('@/pages/create/GiftStepPage')) },
          { path: 'new/target', ...page(() => import('@/pages/create/TargetStepPage')) },
          { path: 'new/people', ...page(() => import('@/pages/create/PeopleStepPage')) },
          { path: 'new/receiver', ...page(() => import('@/pages/create/ReceiverStepPage')) },
          { path: 'new/rules', ...page(() => import('@/pages/create/RulesStepPage')) },
          { path: 'new/deadline', ...page(() => import('@/pages/create/DeadlineStepPage')) },
          { path: 'new/review', ...page(() => import('@/pages/create/ReviewStepPage')) },
          { path: 'funding', ...page(() => import('@/pages/funding/MyFundingPage')) },
          { path: 'funding/invite', ...page(() => import('@/pages/funding/InvitePage')) },
          { path: 'funding/closed', ...page(() => import('@/pages/funding/ClosedPage')) },
          { path: 'funding/card', ...page(() => import('@/pages/funding/ThanksCardPage')) },
          { path: 'funding/history', ...page(() => import('@/pages/funding/HistoryPage')) },
        ],
      },

      // 친구 화면(로그인 없음, 초대 링크로 진입)
      { path: 'i/:inviteToken', ...page(() => import('@/pages/invite/InvitationPage')) },
      { path: 'invite', ...page(() => import('@/pages/invite/InvitationPage')) },
      { path: 'invite/amount', ...page(() => import('@/pages/invite/AmountPage')) },
      { path: 'invite/send', ...page(() => import('@/pages/invite/BeforeSendPage')) },
      { path: 'invite/report', ...page(() => import('@/pages/invite/ReportPage')) },
      { path: 'invite/thanks', ...page(() => import('@/pages/invite/ThankYouPage')) },
      { path: 'invite/status', ...page(() => import('@/pages/invite/StatusPage')) },

      { path: '*', element: <NotFound /> },
    ],
  },
]

const router = createBrowserRouter(routes)

export default function AppRouter() {
  return <RouterProvider router={router} />
}
