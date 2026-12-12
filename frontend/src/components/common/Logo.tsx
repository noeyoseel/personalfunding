import logoUrl from '@/assets/logo.svg'

/** wishmoa. 로고(브랜딩 확정 A안). 높이만 정하면 너비는 자동 */
export default function Logo({ height = 17, alt = 'wishmoa.', className = '' }: { height?: number; alt?: string; className?: string }) {
  return <img src={logoUrl} alt={alt} height={height} width={Math.round((height * 216) / 45)} style={{ height }} className={`w-auto ${className}`} />
}
