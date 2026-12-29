'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import { RefreshCw } from 'lucide-react'

import { IndexStrip } from '@/components/dashboard/IndexCard'
import { MoversPanel } from '@/components/dashboard/MoversPanel'
import { CommentaryPanel } from '@/components/dashboard/CommentaryPanel'
import { BreadthPanel, SectorPanel } from '@/components/dashboard/BreadthSectorPanel'
import { Watchlist } from '@/components/dashboard/Watchlist'
import { NewsPanel } from '@/components/dashboard/NewsPanel'
import { ExplainPanel } from '@/components/ai/LazyExplainPanel'
import { ChatWidget } from '@/components/ai/ChatWidget'
import { newsForAI } from '@/lib/ai-chat'
import { EmptyState, PageHeader } from '@/components/fs'
import { MarketHeatmapLive } from '@/components/market/MarketHeatmapLive'
import { MarketStatusBadge } from '@/components/shared/MarketStatusBadge'
import { useMarketPolling } from '@/lib/useMarketPolling'
import { usePriceAge } from '@/lib/usePriceAge'
import { formatVnDate } from '@/lib/freshness'

import {
  getMarketIndices,
  getMarketCommentary,
  getNewsIntelligence,
} from '@/lib/api'
import type {
  MarketIndex,
  MarketMover,
  MarketBreadth,
  SectorPerformanceResponse,
  MarketCommentaryResponse,
  NewsItem,
  AIExplainRequest,
} from '@/lib/api'

// ─── Page ──────────────────────────────────────────────────────

export default function DashboardPage() {
  const [indices,    setIndices]    = useState<MarketIndex[]>([])
  const [gainers,    setGainers]    = useState<MarketMover[]>([])
  const [losers,     setLosers]     = useState<MarketMover[]>([])
  const [breadth,    setBreadth]    = useState<MarketBreadth | null>(null)
  const [sectors,    setSectors]    = useState<SectorPerformanceResponse | null>(null)
  const [commentary, setCommentary] = useState<MarketCommentaryResponse | null>(null)
  const [news,       setNews]       = useState<NewsItem[]>([])

  const [loadingMain,       setLoadingMain]       = useState(true)
  const [loadingCommentary, setLoadingCommentary] = useState(true)
  const [loadingNews,       setLoadingNews]       = useState(true)
  const [mainFailed,        setMainFailed]        = useState(false)
  const [newsFailed,        setNewsFailed]        = useState(false)
  const [lastUpdated,       setLastUpdated]       = useState<string | null>(null)
  const [syntheticData,     setSyntheticData]     = useState(false)

  const [explainOpen, setExplainOpen] = useState(false)
  const [explainReq,  setExplainReq]  = useState<AIExplainRequest | null>(null)

  const handleExplain = useCallback((req: AIExplainRequest) => {
    setExplainReq(req)
    setExplainOpen(true)
  }, [])

  const aiContext = useMemo(() => ({
    type: 'dashboard',
    title: 'FinSight Market Dashboard',
    data: {
      mainIndex: indices[0],
      breadth,
      topGainers: gainers.slice(0, 5),
      topLosers: losers.slice(0, 5),
      leadingSectors: sectors?.leading?.slice(0, 5) ?? [],
      news: newsForAI(news),
    },
  }), [indices, breadth, gainers, losers, sectors, news])

  const fetchMain = useCallback(async (silent = false) => {
    // Keep rendered data visible during background polling; only the manual
    // first load should replace panels with loading states.
    if (!silent) {
      setLoadingMain(true)
      setLoadingCommentary(true)
      setLoadingNews(true)
    }
    const newsTask = getNewsIntelligence()
      .then((result) => { setNews(result?.items ?? []); setNewsFailed(false) })
      // Lượt làm mới ngầm bị lỗi thì giữ tin đang hiện.
      .catch(() => { if (!silent) { setNews([]); setNewsFailed(true) } })
      .finally(() => {
        if (!silent) setLoadingNews(false)
      })
    try {
      const [idxRes, commentaryRes] = await Promise.allSettled([
        getMarketIndices(),
        getMarketCommentary(),
      ])

      if (!silent) setMainFailed(idxRes.status === 'rejected' && commentaryRes.status === 'rejected')
      if (idxRes.status === 'fulfilled' && idxRes.value?.indices?.length)
        setIndices(idxRes.value.indices)
      if (idxRes.status === 'fulfilled')
        setSyntheticData(idxRes.value.data_mode === 'synthetic-demo')

      if (commentaryRes.status === 'fulfilled' && commentaryRes.value) {
        const data = commentaryRes.value
        setCommentary(data)
        if (data.top_gainers?.length) setGainers(data.top_gainers)
        if (data.top_losers?.length) setLosers(data.top_losers)
        if (data.breadth) setBreadth(data.breadth)
        if (data.leading_sectors || data.weak_sectors) {
          setSectors({
            updated_at: data.updated_at,
            leading: data.leading_sectors ?? [],
            weak: data.weak_sectors ?? [],
          })
        }
      }

      const timestamps = [
        idxRes.status === 'fulfilled' ? idxRes.value.timestamp : null,
        commentaryRes.status === 'fulfilled' ? commentaryRes.value?.updated_at : null,
      ].filter((value): value is string => Boolean(value))
      const parsed = timestamps
        .map((value) => ({ value, time: new Date(value).getTime() }))
        .filter((item) => !Number.isNaN(item.time))
      if (parsed.length) setLastUpdated(parsed.sort((a, b) => b.time - a.time)[0].value)
    } finally {
      if (!silent) {
        setLoadingMain(false)
        setLoadingCommentary(false)
      }
    }
    await newsTask
  }, [])

  useEffect(() => {
    void fetchMain()
  }, [fetchMain])

  const marketStatus = useMarketPolling(() => fetchMain(true), 5 * 60_000)
  const { priceSession } = usePriceAge()

  return (
    <>
      <div className="min-h-screen bg-[var(--fs-surface)] text-[var(--fs-ink)]">
        <div className="mx-auto max-w-[1240px] px-4 pb-20 pt-8 sm:px-6">
          <PageHeader
            title="Tổng quan thị trường"
            loading={loadingMain && !lastUpdated}
            dataMode={indices[0]?.data_mode}
            asOf={lastUpdated}
            source={indices[0]?.source}
            note={priceSession ? `Chỉ số phiên ${formatVnDate(priceSession)}` : undefined}
            actions={
              <>
                <MarketStatusBadge status={marketStatus} />
                <button
                  type="button"
                  onClick={() => void fetchMain()}
                  disabled={loadingMain}
                  className="flex h-8 items-center gap-1.5 rounded-lg border border-[var(--fs-line)] bg-white px-3 text-[13px] hover:bg-[var(--fs-surface)] disabled:opacity-40"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loadingMain ? 'animate-spin' : ''}`} />
                  Làm mới
                </button>
              </>
            }
          />

          {syntheticData && (
            <p role="status" className="mt-3 text-[13px] text-[var(--fs-ink-2)]">
              Đây là dữ liệu minh hoạ, không phải giá thị trường thật.
            </p>
          )}

          <div className="mt-6 space-y-4">
            {mainFailed && (
              <div role="alert" className="rounded-xl border border-[var(--fs-line)] bg-white">
                <EmptyState title="Không tải được dữ liệu thị trường" hint="Máy chủ chưa phản hồi." action={{ label: 'Thử lại', onClick: () => void fetchMain() }} />
              </div>
            )}
            <IndexStrip indices={indices} loading={loadingMain} onExplain={handleExplain} />

            <MarketHeatmapLive height={480} />

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              <NewsPanel
                className="lg:col-span-8"
                items={news}
                loading={loadingNews}
                onRetry={newsFailed ? () => void fetchMain() : undefined}
                onExplain={handleExplain}
              />

              <div className="min-w-0 space-y-4 lg:col-span-4">
                <BreadthPanel breadth={breadth} loading={loadingMain} onExplain={handleExplain} />
                <SectorPanel
                  leading={sectors?.leading ?? []}
                  weak={sectors?.weak ?? []}
                  loading={loadingMain}
                  onExplain={handleExplain}
                />
                <CommentaryPanel commentary={commentary} loading={loadingCommentary} onExplain={handleExplain} />
              </div>

              <MoversPanel
                gainers={gainers}
                losers={losers}
                loading={loadingMain}
                onExplain={handleExplain}
              />
              <Watchlist />
            </div>
          </div>

          <p className="mt-10 text-[12px] text-[var(--fs-muted)]">
            Thông tin chỉ mang tính tham khảo, không phải khuyến nghị đầu tư.
          </p>
        </div>
      </div>

      <ExplainPanel
        isOpen={explainOpen}
        onClose={() => setExplainOpen(false)}
        request={explainReq}
      />

      <ChatWidget contextData={aiContext} />
    </>
  )
}
