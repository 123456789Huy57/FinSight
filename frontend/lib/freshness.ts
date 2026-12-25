import type { MarketDataStatus } from './api'

/** Đủ dài để không báo nhầm trong đợt nghỉ Tết. backend/domain/provider_status.py dùng cùng số này. */
export const STALE_AFTER_WORKING_DAYS = 10

const VN_DAY = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' })

/** Ngày theo giờ Việt Nam, dạng 2026-11-06. */
function vnDay(value: string | Date): string | null {
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) return value
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : VN_DAY.format(date)
}

/** Số ngày thứ Hai đến thứ Sáu tính từ sau `last` tới hết `now`. */
export function workingDaysSince(last: string, now: Date): number | null {
  const from = vnDay(last)
  const to = vnDay(now)
  if (!from || !to) return null
  let count = 0
  for (let day = Date.parse(from) + 86_400_000; day <= Date.parse(to); day += 86_400_000) {
    const weekday = new Date(day).getUTCDay()
    if (weekday !== 0 && weekday !== 6) count += 1
  }
  return count
}

export function isOld(asOf: string | null | undefined, now: Date): boolean {
  if (!asOf) return false
  const days = workingDaysSince(asOf, now)
  return days !== null && days >= STALE_AFTER_WORKING_DAYS
}

/** Phiên cuối có giá, chỉ khi giá thật đã cũ. API lỗi, thiếu trường hoặc dữ liệu minh hoạ thì không báo. */
export function oldPriceSession(status: Partial<MarketDataStatus> | null | undefined, now: Date): string | null {
  if (!status || status.dataMode !== 'market-provider') return null
  return isOld(status.priceAsOf, now) ? status.priceAsOf ?? null : null
}

export function formatVnDate(value: string): string {
  return vnDay(value)?.split('-').reverse().join('/') ?? value
}
