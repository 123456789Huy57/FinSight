'use client'

import { useSyncExternalStore } from 'react'
import { getMarketDataStatus, getNewsIntelligence } from './api'
import { isOld, oldPriceSession } from './freshness'

type PriceAge = { priceSession: string | null; newsDay: string | null }

const NOTHING: PriceAge = { priceSession: null, newsDay: null }
let current = NOTHING
let started = false
const listeners = new Set<() => void>()

/** Hỏi một lần cho cả phiên xem. Menu, dải giá cũ và đầu trang dùng chung kết quả. */
async function load() {
  try {
    const now = new Date()
    const priceSession = oldPriceSession(await getMarketDataStatus(), now)
    if (!priceSession) return
    const news = await getNewsIntelligence({ limit: 1 }).catch(() => null)
    current = { priceSession, newsDay: isOld(news?.as_of, now) ? news?.as_of ?? null : null }
    listeners.forEach((listener) => listener())
  } catch {
    // Không hỏi được thì không kết luận gì về tuổi dữ liệu.
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  if (!started) {
    started = true
    void load()
  }
  return () => { listeners.delete(listener) }
}

export const usePriceAge = (): PriceAge => useSyncExternalStore(subscribe, () => current, () => NOTHING)
