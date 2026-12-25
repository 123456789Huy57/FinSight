'use client'

import { formatVnDate } from '@/lib/freshness'
import { usePriceAge } from '@/lib/usePriceAge'

/** Dải ở đáy màn hình, chỉ hiện khi giá thật đã cũ từ 10 ngày làm việc. Đặt ở đáy để không đẩy trang khi hiện ra. */
export function OldPriceNotice() {
  const { priceSession, newsDay } = usePriceAge()
  return (
    <>
      {priceSession && <div aria-hidden="true" className="h-20 sm:h-12" />}
      <div role="status" className="fixed inset-x-0 bottom-0 z-30">
        {priceSession && (
          <div className="fs-notice border-t border-[var(--fs-line)] bg-[#fff3cd] text-[14px] leading-normal text-[var(--fs-ink)]">
            <p className="mx-auto max-w-[1240px] py-2.5 pl-4 pr-24 sm:pl-6">
              <strong className="font-semibold">Giá cũ.</strong>{' '}
              Phiên đầy đủ gần nhất: {formatVnDate(priceSession)}.
              {newsDay && ` Tin mới nhất: ${formatVnDate(newsDay)}.`}
            </p>
          </div>
        )}
      </div>
    </>
  )
}
