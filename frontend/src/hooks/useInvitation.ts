import { useQuery } from '@tanstack/react-query'
import { invitationService } from '@/services/api'
import { shareService } from '@/services/api'

/** 친구용 초대 요약. 앱으로 돌아올 때 다시 불러와 "끝났어요"를 바로 반영함 */
export function useInvitationSummary(token: string | null) {
  return useQuery({
    queryKey: ['invitation', token],
    queryFn: () => invitationService.getInvitationSummary(token as string),
    enabled: Boolean(token),
    retry: false,
    refetchOnWindowFocus: true,
    staleTime: 10_000,
  })
}

/** 받을 곳(계좌 · 링크)은 브라우저 메모리에도 오래 두지 않음(NFR-09): 캐시를 바로 버림 */
export function useInvitationReceiver(token: string | null) {
  return useQuery({
    queryKey: ['invitation-receiver', token],
    queryFn: () => invitationService.getInvitationReceiver(token as string),
    enabled: Boolean(token),
    retry: false,
    gcTime: 0,
    staleTime: 0,
  })
}

export function useClosingCard(token: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['closing-card', token],
    queryFn: () => shareService.getClosingCardByInvitation(token as string),
    enabled: Boolean(token) && enabled,
    retry: false,
  })
}
