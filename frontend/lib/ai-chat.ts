import type { NewsItem } from './api'
import { HttpError } from './server-wait'

/** Giới hạn của máy chủ cho một câu hỏi. */
export const MAX_QUESTION = 1000

function serverMessage(error: HttpError): string | null {
  try {
    const message = JSON.parse(error.message)?.error?.message
    return typeof message === 'string' && message ? message : null
  } catch {
    return null
  }
}

/** Không có câu trả lời thì nói vì sao, không dựng nhận định thay thế. */
export function aiErrorText(error: unknown): string {
  if (!(error instanceof HttpError)) return 'Không kết nối được máy chủ. Hãy kiểm tra mạng rồi thử lại.'
  if (error.status === 429) return serverMessage(error) ?? 'Đã hỏi quá nhiều lượt. Hãy đợi một lát rồi thử lại.'
  if (error.status === 422) return 'Câu hỏi quá dài hoặc không hợp lệ. Mỗi câu tối đa 1.000 ký tự.'
  return 'AI không trả lời. Hãy thử lại sau.'
}

/** Phần tin gửi kèm câu hỏi: đủ để trả lời, không kèm link, lý do gắn mã hay số đo. */
export const newsForAI = (items: NewsItem[]) =>
  items.slice(0, 5).map((item) => ({
    headline: item.headline.slice(0, 200),
    summary: (item.insight ?? '').slice(0, 400),
    tickers: item.affectedTickers,
    time: item.time,
  }))
