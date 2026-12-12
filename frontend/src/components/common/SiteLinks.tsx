import { LINKS, usableLink } from '@/config/links'

/**
 * 화면 아래 안내줄: 문의 · 신고 창구, 개인정보 처리방침(D-11).
 * 쓸 수 있는 주소가 있는 줄만 보이고, 둘 다 없으면 아무것도 그리지 않음("주소 미정" 글자를 보이지 않음)
 */
export default function SiteLinks({ onAbuseOpen, className = '' }: { onAbuseOpen?: () => void; className?: string }) {
  const abuse = usableLink(LINKS.abuseContact)
  const privacy = usableLink(LINKS.privacyPolicy)
  if (!abuse && !privacy) return null
  return (
    <div className={`space-y-1 text-[12px] text-ink3 ${className}`}>
      {abuse ? (
        <p>
          문의, 신고:{' '}
          <a href={abuse} target="_blank" rel="noopener noreferrer" className="underline" onClick={onAbuseOpen}>
            문의하기
            <span className="sr-only">(새 창으로 열림)</span>
          </a>
        </p>
      ) : null}
      {privacy ? (
        <p>
          <a href={privacy} target="_blank" rel="noopener noreferrer" className="underline">
            개인정보 처리방침
            <span className="sr-only">(새 창으로 열림)</span>
          </a>
        </p>
      ) : null}
    </div>
  )
}
