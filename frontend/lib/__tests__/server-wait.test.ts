import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  GIVE_UP_MS, HttpError, POLL_MS, SLOW_AFTER_MS, getWaitState, mayRecover, waitForServer, withServerWait,
} from '../server-wait'

const ready = (ok: boolean) => ({ ok }) as Response

describe('server-wait', () => {
  beforeEach(() => { vi.useFakeTimers() })
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

  it('chỉ chờ với lỗi cổng, lỗi mạng và hết giờ', () => {
    expect(mayRecover(new HttpError(502, ''))).toBe(true)
    expect(mayRecover(new TypeError('Failed to fetch'))).toBe(true)
    expect(mayRecover(new DOMException('', 'AbortError'))).toBe(true)
    expect(mayRecover(new HttpError(404, ''))).toBe(false)
    expect(mayRecover(new HttpError(500, ''))).toBe(false)
  })

  it('chờ /ready rồi gọi lại đúng một lần', async () => {
    const poll = vi.fn().mockResolvedValueOnce(ready(false)).mockResolvedValue(ready(true))
    vi.stubGlobal('fetch', poll)
    const run = vi.fn().mockRejectedValueOnce(new HttpError(502, '')).mockResolvedValue('ok')
    const result = withServerWait(run)
    await vi.advanceTimersByTimeAsync(0)
    expect(getWaitState().phase).toBe('waking')
    await vi.advanceTimersByTimeAsync(POLL_MS)
    await expect(result).resolves.toBe('ok')
    expect(run).toHaveBeenCalledTimes(2)
    expect(poll).toHaveBeenCalledTimes(2)
    expect(getWaitState().phase).toBe('idle')
  })

  it('nhiều request dùng chung một vòng hỏi', async () => {
    const poll = vi.fn().mockResolvedValue(ready(true))
    vi.stubGlobal('fetch', poll)
    const run = () => vi.fn().mockRejectedValueOnce(new HttpError(503, '')).mockResolvedValue(1)
    await Promise.all([withServerWait(run()), withServerWait(run()), withServerWait(run())])
    expect(poll).toHaveBeenCalledTimes(1)
  })

  it('báo lỗi gốc khi hết thời gian chờ', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(ready(false)))
    const run = vi.fn().mockRejectedValue(new HttpError(502, 'gốc'))
    const result = expect(withServerWait(run)).rejects.toThrow('gốc')
    await vi.advanceTimersByTimeAsync(GIVE_UP_MS + POLL_MS)
    await result
    expect(run).toHaveBeenCalledTimes(1)
    expect(getWaitState().phase).toBe('idle')
  })

  it('lỗi 404 trả về ngay, không hỏi /ready', async () => {
    const poll = vi.fn()
    vi.stubGlobal('fetch', poll)
    await expect(withServerWait(() => Promise.reject(new HttpError(404, 'x')))).rejects.toThrow('x')
    expect(poll).not.toHaveBeenCalled()
  })

  it('request chậm chuyển sang trạng thái slow rồi trở lại idle', async () => {
    let done: (value: string) => void = () => undefined
    const result = withServerWait(() => new Promise<string>((resolve) => { done = resolve }))
    await vi.advanceTimersByTimeAsync(SLOW_AFTER_MS)
    expect(getWaitState().phase).toBe('slow')
    done('ok')
    await result
    expect(getWaitState().phase).toBe('idle')
  })

  it('waitForServer trả true ngay khi máy chủ đã sẵn sàng', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(ready(true)))
    await expect(waitForServer()).resolves.toBe(true)
  })
})
