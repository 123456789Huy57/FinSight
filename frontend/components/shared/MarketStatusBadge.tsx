'use client'

import type { MarketStatus, MarketSession } from '@/lib/api'
import { usePriceAge } from '@/lib/usePriceAge'

const SESSION_LABEL: Record<MarketSession, string> = {
  morning:     'Phiên sáng',
  afternoon:   'Phiên chiều',
  lunch_break: 'Nghỉ trưa',
  pre_open:    'Chưa mở',
  closed:      'Đã đóng',
  weekend:     'Cuối tuần',
}

interface Props {
  status: MarketStatus | null
  className?: string
}

export function MarketStatusBadge({ status, className = '' }: Props) {
  const { priceSession } = usePriceAge()

  if (!status) {
    return (
      <span className={`inline-flex items-center gap-1.5 whitespace-nowrap text-[12px] text-[var(--fs-muted)] ${className}`}>
        <span className="h-1.5 w-1.5 rounded-full bg-[var(--fs-muted)]" />
        Đang kiểm tra
      </span>
    )
  }

  // Sàn đang mở nhưng giá trên trang đã cũ thì không dùng chấm xanh.
  const open = status.is_open && !priceSession
  const session = SESSION_LABEL[status.session] ?? 'Thị trường'
  const label = status.is_open && priceSession ? `${session}, giá cũ` : session

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap text-[12px] text-[var(--fs-muted)] ${className}`}
      title={`Giờ máy chủ: ${new Date(status.server_time).toLocaleTimeString('vi-VN')}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${open ? 'bg-[var(--fs-up)]' : 'bg-[var(--fs-muted)]'}`} />
      {label}
    </span>
  )
}
