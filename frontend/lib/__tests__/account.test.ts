import { afterEach, describe, expect, it, vi } from 'vitest'
import { ACCESS_TOKEN_KEY, accountFetch } from '../account'

afterEach(() => vi.unstubAllGlobals())

describe('accountFetch', () => {
  it('chỉ gửi một Authorization khi nơi gọi đã truyền sẵn header', async () => {
    const send = vi.fn(async (_path: string, init: RequestInit) => {
      void init
      return new Response('{}', { status: 200 })
    })
    vi.stubGlobal('sessionStorage', { getItem: (key: string) => (key === ACCESS_TOKEN_KEY ? 'abc' : null) })
    vi.stubGlobal('fetch', send)

    await accountFetch('/api/v1/portfolio/positions', { headers: { Authorization: 'Bearer abc' } })

    expect(new Headers(send.mock.calls[0][1].headers).get('authorization')).toBe('Bearer abc')
  })
})
