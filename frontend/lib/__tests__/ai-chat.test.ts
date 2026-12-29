import { NextRequest } from 'next/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { POST } from '../../app/api/v1/[...path]/route'
import type { NewsItem } from '../api'
import { aiErrorText, newsForAI } from '../ai-chat'
import { HttpError } from '../server-wait'

const body = (message: string) => JSON.stringify({ error: { code: 'X', message } })

describe('AI không trả lời thì nói đúng lý do', () => {
  it('hết lượt: dùng câu của máy chủ', () => {
    expect(aiErrorText(new HttpError(429, body('Bạn đã hỏi 20 lần trong một phút.')))).toBe('Bạn đã hỏi 20 lần trong một phút.')
    expect(aiErrorText(new HttpError(429, '<html>'))).toMatch(/quá nhiều lượt/)
  })
  it('model lỗi khác với mất kết nối và câu hỏi quá dài', () => {
    const texts = [new HttpError(503, body('x')), new TypeError('fetch failed'), new HttpError(422, body('x'))].map(aiErrorText)
    expect(texts[0]).toMatch(/AI không trả lời/)
    expect(texts[1]).toMatch(/Không kết nối được/)
    expect(texts[2]).toMatch(/1\.000 ký tự/)
    expect(new Set(texts).size).toBe(3)
  })
})

it('trang Tin tức chỉ gửi tiêu đề, tóm tắt và mã, đủ ngắn cho 5 tin dài', () => {
  const item = { id: 'a'.repeat(36), headline: 'Hòa Phát báo lãi '.repeat(10), insight: 'Nội dung tóm tắt '.repeat(100), affectedTickers: ['HPG'],
    url: 'https://example.test/' + 'x'.repeat(300), time: '2026-12-29T01:00:00Z', source: 'VnExpress', marketImpact: 'Tích cực', reactions: [], linkEvidence: [] } as unknown as NewsItem
  const sent = newsForAI([item, item, item, item, item, item, item])
  expect(sent).toHaveLength(5)
  expect(Object.keys(sent[0]).sort()).toEqual(['headline', 'summary', 'tickers', 'time'])
  expect(JSON.stringify(sent).length).toBeLessThan(4_000)
})

describe('proxy chuyển địa chỉ người dùng cho giới hạn lượt AI', () => {
  afterEach(() => vi.unstubAllGlobals())
  const send = async (path: string[], headers: Record<string, string>) => {
    const fetcher = vi.fn<typeof fetch>(async () => new Response('{}'))
    vi.stubGlobal('fetch', fetcher)
    await POST(new NextRequest('http://web/api', { method: 'POST', body: '{}', headers }), { params: Promise.resolve({ path }) })
    return new Headers(fetcher.mock.calls[0][1]?.headers)
  }
  it('lấy địa chỉ đầu tiên, không tin header do người dùng tự đặt', async () => {
    const headers = await send(['ai', 'chat'], { 'x-forwarded-for': '203.0.113.7, 10.0.0.1', 'x-finsight-client': 'gia' })
    expect(headers.get('x-finsight-client')).toBe('203.0.113.7')
  })
  it('chỉ gửi cho đường dẫn AI, và bỏ trống khi không biết địa chỉ', async () => {
    expect((await send(['auth', 'login'], { 'x-forwarded-for': '203.0.113.7' })).get('x-finsight-client')).toBeNull()
    expect((await send(['ai', 'chat'], {})).get('x-finsight-client')).toBeNull()
  })
})
