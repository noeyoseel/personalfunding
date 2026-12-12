import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import AppRouter from '@/router'

/** 서버 상태는 TanStack Query가 맡음. 화면 상태는 React 기본 기능만 씀(HL 6.1.2) */
const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: false },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppRouter />
    </QueryClientProvider>
  )
}
