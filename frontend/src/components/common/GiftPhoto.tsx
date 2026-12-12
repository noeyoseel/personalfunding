import { useState, type ReactNode } from 'react'

interface GiftPhotoProps {
  src?: string | null
  alt: string
  /** 사진이 없거나 불러오지 못했을 때 보일 것 */
  fallback: ReactNode
  className?: string
}

/** 선물 사진. 주소가 없거나 불러오지 못하면 대신 그림(fallback)을 보임 */
export default function GiftPhoto({ src, alt, fallback, className = '' }: GiftPhotoProps) {
  const [failed, setFailed] = useState<string | null>(null)
  if (!src || failed === src) return <>{fallback}</>
  return <img src={src} alt={alt} className={className} onError={() => setFailed(src)} />
}
