'use client'

import dynamic from 'next/dynamic'
import type { AIExplainRequest } from '@/lib/api'

const Panel = dynamic(() => import('./ExplainPanel').then((m) => m.ExplainPanel), { ssr: false })

/** Chỉ tải mã của khung giải thích khi người dùng bấm lần đầu. */
export function ExplainPanel(props: { isOpen: boolean; onClose: () => void; request: AIExplainRequest | null }) {
  return props.request ? <Panel {...props} /> : null
}
