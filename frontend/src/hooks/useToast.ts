import { createContext, useContext } from 'react'

export type ShowToast = (message: string) => void

export const ToastContext = createContext<ShowToast>(() => undefined)

/** 짧은 알림 띄우기. 사용: `const toast = useToast(); toast('링크를 복사했어요')` */
export const useToast = (): ShowToast => useContext(ToastContext)
