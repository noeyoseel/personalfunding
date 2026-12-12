import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Sheet from '@/components/common/Sheet'
import { LINKS, usableLink } from '@/config/links'
import { useIsLoggedIn } from '@/store'
import IconMenu from '~icons/solar/hamburger-menu-linear'
import IconOpen from '~icons/solar/arrow-right-up-linear'
import IconRight from '~icons/solar/alt-arrow-right-linear'
import WithdrawSheet from './WithdrawSheet'

const ROW = 'flex min-h-[52px] w-full items-center justify-between gap-3 px-1 text-left text-[16px] font-semibold'

/**
 * 주인공 화면 머리 오른쪽 메뉴(D-09): 내 펀딩 기록 · 문의 · 약관 · 처리방침 · 탈퇴.
 * 받음 확인을 마친 뒤에도 기록과 탈퇴로 갈 수 있게 늘 보이는 입구. 로그인 안 됐으면 그리지 않음
 */
export default function OwnerMenu({ className = '' }: { className?: string }) {
  const navigate = useNavigate()
  const loggedIn = useIsLoggedIn()
  const [open, setOpen] = useState(false)
  const [withdraw, setWithdraw] = useState(false)

  if (!loggedIn) return null

  const links = [
    { label: '문의하기', url: usableLink(LINKS.abuseContact) },
    { label: '이용약관', url: usableLink(LINKS.terms) },
    { label: '개인정보 처리방침', url: usableLink(LINKS.privacyPolicy) },
  ].filter((l) => l.url)

  return (
    <>
      <button
        type="button"
        className={`grid h-11 w-11 shrink-0 place-items-center rounded-m text-ink ${className}`}
        aria-label="메뉴"
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <IconMenu width={24} height={24} aria-hidden="true" />
      </button>

      <Sheet open={open} title="메뉴" onClose={() => setOpen(false)}>
        <ul className="mt-3 divide-y divide-line">
          <li>
            <button
              type="button"
              className={ROW}
              onClick={() => {
                setOpen(false)
                navigate('/funding/history')
              }}
            >
              내 펀딩 기록
              <IconRight width={20} height={20} className="text-ink3" aria-hidden="true" />
            </button>
          </li>
          {links.map((l) => (
            <li key={l.label}>
              <a href={l.url} target="_blank" rel="noopener noreferrer" className={ROW}>
                {l.label}
                <IconOpen width={18} height={18} className="text-ink3" aria-hidden="true" />
                <span className="sr-only">(새 창으로 열림)</span>
              </a>
            </li>
          ))}
        </ul>
        <div className="mt-4 border-t border-line pt-2">
          <button
            type="button"
            className="min-h-[44px] text-[13px] text-ink3 underline underline-offset-4"
            onClick={() => {
              setOpen(false)
              setWithdraw(true)
            }}
          >
            탈퇴하기
          </button>
        </div>
      </Sheet>

      <WithdrawSheet open={withdraw} onClose={() => setWithdraw(false)} />
    </>
  )
}
