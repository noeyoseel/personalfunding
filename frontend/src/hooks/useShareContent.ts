import { useQuery } from '@tanstack/react-query'
import { shareService } from '@/services/api'

export const useInviteMessages = () =>
  useQuery({ queryKey: ['invite-messages'], queryFn: shareService.listInviteMessages, staleTime: 600_000 })

export const useClosingPhrases = () =>
  useQuery({ queryKey: ['closing-phrases'], queryFn: shareService.listClosingCardPhrases, staleTime: 600_000 })
