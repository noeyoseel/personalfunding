import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fundingService } from '@/services/api'
import { ownerStore } from '@/store'
import type { FundingOwnerResponse } from '@/types/funding'

export const ownerKey = (fundingId: string | null) => ['owner-funding', fundingId] as const

/** 내 펀딩 한 건. 앱으로 돌아올 때(포커스) 다시 불러와 새 알림을 반영함(NFR-02) */
export function useOwnerFunding() {
  const { fundingId } = ownerStore.use()
  return useQuery<FundingOwnerResponse>({
    queryKey: ownerKey(fundingId),
    queryFn: () => fundingService.getOwnerFunding(fundingId as string),
    enabled: Boolean(fundingId),
    refetchOnWindowFocus: true,
    staleTime: 5_000,
  })
}

export function useReports(fundingId: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['owner-reports', fundingId],
    queryFn: () => fundingService.listFundingReports(fundingId as string),
    enabled: Boolean(fundingId) && enabled,
    refetchOnWindowFocus: true,
    staleTime: 5_000,
  })
}

/** 한 사람 몫(주인공에게만 보임). 인원을 빠르게 바꿀 때를 위해 값이 바뀔 때마다 새로 부름 */
export function useBurden(fundingId: string | null, targetAmount: number, friendCount: number) {
  return useQuery({
    queryKey: ['burden', fundingId, targetAmount, friendCount],
    queryFn: () => fundingService.getBurdenEstimate(fundingId as string, { targetAmount, friendCount }),
    enabled: Boolean(fundingId) && targetAmount > 0,
    placeholderData: (previous) => previous,
    staleTime: 60_000,
  })
}

/** 단계 저장 뒤 서버 초안을 다시 불러오도록 표시를 지움 */
export function useInvalidateOwner() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['owner-funding'] })
}

export function useCreateFunding() {
  return useMutation({ mutationFn: fundingService.createFunding })
}
