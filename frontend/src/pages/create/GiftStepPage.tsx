import GiftPhoto from '@/components/common/GiftPhoto'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Field from '@/components/common/Field'
import { LoadError, ScreenSkeleton } from '@/components/common/LoadState'
import StepScreen from '@/components/common/StepScreen'
import { useFromReview } from '@/hooks/useFromReview'
import { POLICY } from '@/config/policy'
import { useInitOnce } from '@/hooks/useInitOnce'
import { ownerKey, useOwnerFunding } from '@/hooks/useOwner'
import { fundingService, shareService } from '@/services/api'
import { draftStore, ownerStore } from '@/store'
import { errorMessage } from '@/utils/errors'
import { formatMoneyInput, toNumber } from '@/utils/format'
import { shrinkImage } from '@/utils/image'
import { useQueryClient } from '@tanstack/react-query'
import IconCamera from '~icons/solar/camera-linear'

interface Photo {
  key: string
  /** 화면에 보일 주소(방금 고른 사진은 내 휴대폰 안 주소, 불러온 사진은 서버 주소) */
  url: string
}

export default function GiftStepPage() {
  const navigate = useNavigate()
  const fromReview = useFromReview()
  const queryClient = useQueryClient()
  const owner = useOwnerFunding()
  const fileInput = useRef<HTMLInputElement>(null)

  const [name, setName] = useState('')
  const [price, setPrice] = useState('')
  const [shopUrl, setShopUrl] = useState('')
  const [photo, setPhoto] = useState<Photo | null>(null)
  const [uploading, setUploading] = useState(false)
  const [photoError, setPhotoError] = useState('')
  const [saving, setSaving] = useState(false)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [serverError, setServerError] = useState('')

  // 서버 초안이 있으면 그 값을, 없으면 이 휴대폰에 남겨 둔 임시 내용(24시간)을 채움
  useInitOnce(owner.data, (data) => {
    const gift = data.gift
    if (gift?.name) {
      setName(gift.name)
      setPrice(gift.price ? gift.price.toLocaleString('ko-KR') : '')
      setShopUrl(gift.shopUrl ?? '')
      if (gift.photoKey && gift.photoUrl) setPhoto({ key: gift.photoKey, url: gift.photoUrl })
      return
    }
    const draft = draftStore.get()
    if (draft) {
      setName(draft.name)
      setPrice(draft.price)
      setShopUrl(draft.shopUrl)
      if (draft.photoKey && draft.photoUrl) setPhoto({ key: draft.photoKey, url: draft.photoUrl })
    }
  })

  // 입력할 때마다 임시 저장(글자 항목 + 업로드가 끝난 photoKey만)
  useEffect(() => {
    if (!name && !price && !shopUrl && !photo) return
    draftStore.set({ name, price, shopUrl, photoKey: photo?.key ?? null, photoUrl: photo?.url ?? null })
  }, [name, price, shopUrl, photo])

  async function pickPhoto(file: File | undefined) {
    if (!file) return
    setPhotoError('')
    setUploading(true)
    try {
      const blob = await shrinkImage(file)
      const res = await shareService.uploadPhoto(blob)
      setPhoto({ key: res.photoKey, url: URL.createObjectURL(blob) })
      setErrors((prev) => ({ ...prev, giftMedia: '' }))
    } catch (e) {
      setPhotoError(errorMessage(e, '사진을 올리지 못했어요. 다른 사진으로 다시 시도해 주세요.'))
    } finally {
      setUploading(false)
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  function validate(): boolean {
    const next: Record<string, string> = {}
    if (!name.trim()) next.giftName = '이 칸을 채워 주세요.'
    if (!toNumber(price)) next.giftPrice = '이 칸을 채워 주세요.'
    const url = shopUrl.trim()
    if (url && !/^https?:\/\/\S+$/.test(url)) next.giftMedia = 'https://로 시작하는 쇼핑몰 주소를 넣어 주세요.'
    else if (!photo && !url) next.giftMedia = '사진이나 쇼핑몰 주소 중 하나는 꼭 넣어 주세요.'
    setErrors(next)
    return Object.keys(next).length === 0
  }

  async function next() {
    setServerError('')
    if (!validate()) return
    const fundingId = ownerStore.get().fundingId
    if (!fundingId) return
    setSaving(true)
    try {
      await fundingService.updateGift(fundingId, {
        name: name.trim(),
        price: toNumber(price),
        shopUrl: shopUrl.trim() || null,
        photoKey: photo?.key ?? null,
      })
      draftStore.clear()
      await queryClient.invalidateQueries({ queryKey: ownerKey(fundingId) })
      navigate(fromReview ? '/new/review' : '/new/target')
    } catch (e) {
      setServerError(errorMessage(e))
    } finally {
      setSaving(false)
    }
  }

  if (owner.isLoading) return <ScreenSkeleton />
  if (owner.isError) return <LoadError message="내용을 불러오지 못했어요." onRetry={() => owner.refetch()} />

  return (
    <StepScreen title="선물 올리기" step={1} onNext={next} loading={saving} nextDisabled={uploading} error={serverError}>
      <h2 className="title">
        갖고 싶은 선물을
        <br />
        알려 주세요
      </h2>
      <input
        ref={fileInput}
        type="file"
        accept="image/*"
        className="hidden"
        aria-hidden="true"
        tabIndex={-1}
        onChange={(e) => void pickPhoto(e.target.files?.[0])}
      />
      <button
        type="button"
        className="relative mt-6 grid aspect-[4/3] w-full place-items-center overflow-hidden rounded-xl2 border border-dashed border-peach bg-soft text-center"
        aria-label={photo ? '다시 누르면 지워요. 올린 선물 사진 지우기' : undefined}
        disabled={uploading}
        onClick={() => (photo ? setPhoto(null) : fileInput.current?.click())}
      >
        {photo ? (
          <span className="absolute inset-0">
            <GiftPhoto
              src={photo.url}
              alt="올린 선물 사진"
              className="h-full w-full object-cover"
              fallback={
                <span className="grid h-full w-full place-items-center px-6 text-[14px] text-ink2">
                  선물 사진을 불러오지 못했어요
                </span>
              }
            />
            <span className="absolute bottom-3 left-3 rounded-m bg-white/90 px-2.5 py-1 text-[12px] text-ink2">
              다시 누르면 지워요
            </span>
          </span>
        ) : uploading ? (
          <span className="flex flex-col items-center gap-2 text-ink2">
            <span className="spinner" aria-hidden="true" />
            <span className="text-[14px]">사진을 올리는 중</span>
          </span>
        ) : (
          <span>
            <IconCamera width={32} height={32} className="mx-auto text-accent" aria-hidden="true" />
            <span className="mt-2 block text-[14px] text-ink2">선물 사진 올리기</span>
          </span>
        )}
      </button>
      {photoError ? (
        <p className="error" role="alert">
          {photoError}
        </p>
      ) : null}
      <div className="mt-6">
        <Field label="선물 이름" value={name} onChange={setName} maxLength={POLICY.giftNameMax} error={errors.giftName} />
      </div>
      <div className="mt-5">
        <Field
          label="가격"
          value={price}
          onChange={(v) => setPrice(formatMoneyInput(v))}
          money
          error={errors.giftPrice}
        />
      </div>
      <div className="mt-5">
        <Field
          label="쇼핑몰 주소"
          value={shopUrl}
          onChange={setShopUrl}
          placeholder="https://"
          inputMode="url"
          hint="직접 찍은 사진이나 쇼핑몰 주소를 붙여 주세요. 둘 중 하나는 꼭 필요해요."
          error={errors.giftMedia}
        />
      </div>
    </StepScreen>
  )
}
