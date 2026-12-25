import { describe, expect, it } from 'vitest'

import { formatVnDate, isOld, oldPriceSession, workingDaysSince } from '../freshness'

const at = (value: string) => new Date(value)
const status = (over = {}) => ({ dataMode: 'market-provider' as const, priceAsOf: '2026-11-06', ...over })

describe('tuổi dữ liệu', () => {
  it('đếm ngày làm việc theo giờ Việt Nam, bỏ cuối tuần', () => {
    expect(workingDaysSince('2026-11-06', at('2026-11-08T10:00:00+07:00'))).toBe(0)
    expect(workingDaysSince('2026-11-06', at('2026-11-10T00:30:00+07:00'))).toBe(2)
    expect(workingDaysSince('2026-11-06', at('2026-11-01T10:00:00+07:00'))).toBe(0)
    expect(workingDaysSince('không rõ', at('2026-11-10T10:00:00+07:00'))).toBeNull()
  })

  it('từ 10 ngày làm việc mới coi là cũ', () => {
    expect(isOld('2026-11-06', at('2026-11-19T10:00:00+07:00'))).toBe(false)
    expect(isOld('2026-11-06', at('2026-11-20T10:00:00+07:00'))).toBe(true)
  })

  it('giá cũ 45 ngày thì trả về phiên cuối, kể cả khi API báo current', () => {
    expect(oldPriceSession(status({ status: 'current', stale: false }), at('2026-12-21T10:00:00+07:00'))).toBe('2026-11-06')
  })

  it('thiếu trường, API lỗi hoặc dữ liệu minh hoạ thì không báo', () => {
    const now = at('2026-12-21T10:00:00+07:00')
    expect(oldPriceSession(null, now)).toBeNull()
    expect(oldPriceSession({}, now)).toBeNull()
    expect(oldPriceSession(status({ priceAsOf: null }), now)).toBeNull()
    expect(oldPriceSession(status({ priceAsOf: undefined }), now)).toBeNull()
    expect(oldPriceSession(status({ dataMode: 'synthetic-demo' }), now)).toBeNull()
  })

  it('viết ngày kiểu Việt Nam, giờ UTC cuối ngày sang ngày sau', () => {
    expect(formatVnDate('2026-11-06')).toBe('06/11/2026')
    expect(formatVnDate('2026-11-10T18:00:00+00:00')).toBe('11/11/2026')
  })
})
