'use client'

import { useEffect, useState, useSyncExternalStore } from 'react'
import { getServerWaitState, getWaitState, subscribeWait } from '@/lib/server-wait'

/** Thanh báo khi máy chủ miễn phí đang khởi động hoặc trả dữ liệu chậm. */
export function ServerNotice() {
  const { phase, since } = useSyncExternalStore(subscribeWait, getWaitState, getServerWaitState)
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    if (phase !== 'waking') return
    const tick = () => setSeconds(Math.round((Date.now() - since) / 1000))
    tick()
    const id = setInterval(tick, 1000)
    return () => clearInterval(id)
  }, [phase, since])

  return (
    <div role="status" className="pointer-events-none fixed inset-x-4 bottom-4 z-40 sm:right-auto sm:w-[380px]">
      {phase !== 'idle' && (
        <div className="fs-notice rounded-xl border border-[var(--fs-line)] bg-[var(--fs-ink)] px-4 py-3 text-white">
          <p className="text-[14px] font-medium">
            {phase === 'waking' ? 'Máy chủ đang khởi động' : 'Dữ liệu đang tải chậm hơn thường lệ'}
          </p>
          {phase === 'waking' && (
            <p className="mt-1 text-[13px] leading-relaxed text-white/75">
              Bản miễn phí tự tắt khi không có người xem, lần mở đầu có thể mất khoảng một phút. Dữ liệu sẽ tự hiện.
              {seconds >= 5 && <span aria-hidden="true" className="tabular-nums"> Đã chờ {seconds} giây.</span>}
            </p>
          )}
        </div>
      )}
    </div>
  )
}
