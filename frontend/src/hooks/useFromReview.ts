import { useSearchParams } from 'react-router-dom'

/** 마지막 확인 화면의 "고치기"로 들어온 단계 화면인지(주 버튼이 "확인으로 돌아가기"가 됨) */
export function useFromReview(): boolean {
  const [params] = useSearchParams()
  return params.get('from') === 'review'
}
