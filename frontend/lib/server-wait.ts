// Bản miễn phí trên Render tắt máy chủ khi không có người dùng. Lúc mở lại, trang web lên trước
// còn API và database lên sau, nên các request đầu tiên trả 502/503/504 hoặc bị ngắt.
// File này gom mọi request vào một lượt chờ chung thay vì để từng khung báo lỗi riêng.

export type WaitPhase = 'idle' | 'slow' | 'waking'
export type WaitState = { phase: WaitPhase; since: number }

export const SLOW_AFTER_MS = 4_000
export const POLL_MS = 2_500
export const GIVE_UP_MS = 75_000

const IDLE: WaitState = { phase: 'idle', since: 0 }
let state: WaitState = IDLE
let waking = false
let slowCount = 0
let pending: Promise<boolean> | null = null
const listeners = new Set<() => void>()

function publish() {
  const phase: WaitPhase = waking ? 'waking' : slowCount > 0 ? 'slow' : 'idle'
  if (phase === state.phase) return
  state = phase === 'idle' ? IDLE : { phase, since: Date.now() }
  listeners.forEach((listener) => listener())
}

export function subscribeWait(listener: () => void): () => void {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}
export const getWaitState = (): WaitState => state
export const getServerWaitState = (): WaitState => IDLE

export class HttpError extends Error {
  constructor(readonly status: number, message: string) {
    super(message)
    this.name = 'HttpError'
  }
}

/** Lỗi có thể tự hết khi máy chủ khởi động xong. Lỗi 4xx và 500 là lỗi thật nên không chờ. */
export function mayRecover(error: unknown): boolean {
  if (error instanceof HttpError) return [502, 503, 504].includes(error.status)
  if (error instanceof DOMException) return error.name === 'AbortError'
  return error instanceof TypeError
}

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

async function isReady(): Promise<boolean> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 10_000)
  try {
    return (await fetch('/ready', { cache: 'no-store', signal: controller.signal })).ok
  } catch {
    return false
  } finally {
    clearTimeout(timer)
  }
}

/** Hỏi /ready đến khi máy chủ sẵn sàng. Mọi nơi gọi dùng chung một vòng hỏi. */
export function waitForServer(): Promise<boolean> {
  if (pending) return pending
  const deadline = Date.now() + GIVE_UP_MS
  waking = true
  publish()
  pending = (async () => {
    try {
      while (Date.now() < deadline) {
        if (await isReady()) return true
        await sleep(POLL_MS)
      }
      return false
    } finally {
      waking = false
      pending = null
      publish()
    }
  })()
  return pending
}

/** Chạy một request chỉ đọc. Nếu máy chủ đang khởi động thì chờ rồi gọi lại đúng một lần. */
export async function withServerWait<T>(run: () => Promise<T>): Promise<T> {
  let counted = false
  const timer = setTimeout(() => { counted = true; slowCount += 1; publish() }, SLOW_AFTER_MS)
  try {
    try {
      return await run()
    } catch (error) {
      if (!mayRecover(error) || !(await waitForServer())) throw error
      return await run()
    }
  } finally {
    clearTimeout(timer)
    if (counted) { slowCount -= 1; publish() }
  }
}
