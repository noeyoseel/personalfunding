import { PHOTO } from '@/config/policy'

/**
 * 사진을 보내기 전에 긴 변 2048px JPEG로 줄임(HL 6.1.2). 읽을 수 없는 형식(일부 HEIC 등)은
 * 한도(10MB) 안이면 원본을 그대로 보내 서버가 처리하게 함.
 */
export async function shrinkImage(file: File): Promise<Blob> {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
    const scale = Math.min(1, PHOTO.maxSide / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('canvas unavailable')
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    bitmap.close()
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', PHOTO.quality))
    if (blob) return blob
    throw new Error('encode failed')
  } catch {
    if (file.size <= PHOTO.maxBytes) return file
    throw new Error('photo too large')
  }
}
