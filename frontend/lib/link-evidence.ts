import type { LinkEvidence } from './api'

const FIELD = { headline: 'tiêu đề', summary: 'tóm tắt' } as const

/** Câu giải thích vì sao một mã được gắn vào tin, viết từ bằng chứng của API. */
export function linkReason(e: LinkEvidence): string {
  if (!e.matchType || !e.matchedText || !e.field) return 'không còn thấy từ khớp trong tiêu đề hay tóm tắt.'
  if (e.matchType === 'ticker') return `${FIELD[e.field]} có mã “${e.matchedText}”.`
  return `${FIELD[e.field]} có “${e.matchedText}”, khớp với tên công ty${e.companyName ? ` ${e.companyName}` : ''}.`
}

export type HeadlinePart = { text: string; hit: boolean }

/** Tách tiêu đề thành các đoạn, đánh dấu những từ đã khớp với mã. */
export function markHeadline(headline: string, evidence: LinkEvidence[]): HeadlinePart[] {
  const ranges = evidence.flatMap((e) => {
    if (e.field !== 'headline' || !e.matchedText) return []
    const word = e.matchedText.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    const found = new RegExp(`(?<![A-Za-z0-9])${word}(?![A-Za-z0-9])`).exec(headline)
    return found ? [[found.index, found.index + e.matchedText.length] as const] : []
  }).sort((a, b) => a[0] - b[0])

  const parts: HeadlinePart[] = []
  let at = 0
  for (const [start, end] of ranges) {
    if (start < at) continue
    if (start > at) parts.push({ text: headline.slice(at, start), hit: false })
    parts.push({ text: headline.slice(start, end), hit: true })
    at = end
  }
  if (at < headline.length) parts.push({ text: headline.slice(at), hit: false })
  return parts
}
