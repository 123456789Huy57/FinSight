'use client'

import dynamic from 'next/dynamic'
import { useEffect, useRef, useState } from 'react'
import { HeatmapSkeleton } from '@/components/market/HeatmapSkeleton'

const Heatmap = dynamic(() => import('@/components/market/MarketHeatmapLive').then((m) => m.MarketHeatmapLive), { ssr: false })

/** Trang đầu: bản đồ nhiệt nằm dưới màn hình đầu, nên chỉ tải mã và dữ liệu khi sắp cuộn tới. */
export function HeatmapWhenNear({ height }: { height: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const [near, setNear] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { setNear(true); observer.disconnect() }
    }, { rootMargin: '200px 0px' })
    // Chờ biểu đồ phía trên dựng xong; trước đó khung này còn nằm cao hơn vị trí thật.
    const timer = setTimeout(() => observer.observe(el), 600)
    return () => { clearTimeout(timer); observer.disconnect() }
  }, [])

  return <div ref={ref}>{near ? <Heatmap height={height} /> : <HeatmapSkeleton height={height} />}</div>
}
