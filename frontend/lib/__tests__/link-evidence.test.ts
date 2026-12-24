import { describe, expect, it } from 'vitest'
import type { LinkEvidence } from '../api'
import { linkReason, markHeadline } from '../link-evidence'

const row = (over: Partial<LinkEvidence> = {}): LinkEvidence => ({
  symbol: 'HPG', matchType: 'company_name', matchedText: 'Hòa Phát', field: 'headline', companyName: 'Tập đoàn Hòa Phát', ...over,
})
const ticker = row({ symbol: 'VCB', matchType: 'ticker', matchedText: 'VCB', companyName: null })

describe('linkReason', () => {
  it('nói rõ từ nào khớp và nằm ở đâu', () => {
    expect(linkReason(row())).toBe('tiêu đề có “Hòa Phát”, khớp với tên công ty Tập đoàn Hòa Phát.')
    expect(linkReason({ ...ticker, field: 'summary' })).toBe('tóm tắt có mã “VCB”.')
  })
  it('không bịa lý do khi không còn từ khớp', () => {
    expect(linkReason(row({ matchType: null, matchedText: null, field: null }))).toMatch(/không còn thấy/)
  })
})

describe('markHeadline', () => {
  it('đánh dấu đúng từ, giữ nguyên toàn bộ tiêu đề', () => {
    const text = 'XVCB và VCB, Hòa Phát cùng tăng'
    const parts = markHeadline(text, [row(), ticker])
    expect(parts.map((p) => p.text).join('')).toBe(text)
    expect(parts.filter((p) => p.hit).map((p) => p.text)).toEqual(['VCB', 'Hòa Phát'])
    expect(parts[0]).toEqual({ text: 'XVCB và ', hit: false })
  })
  it('bỏ qua từ chỉ có trong tóm tắt', () => {
    expect(markHeadline('Tin khác', [{ ...ticker, field: 'summary' }])).toEqual([{ text: 'Tin khác', hit: false }])
  })
})
