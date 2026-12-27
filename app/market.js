import { z } from 'zod'

const DAY_MS = 86_400_000
const FRESH_MS = 48 * 3_600_000

export const observationSchema = z
  .strictObject({
    market: z.enum(['VN', 'US']),
    currency: z.enum(['VND', 'USD']),
    shop: z.string().min(1),
    variantId: z.string().min(1),
    name: z.string().min(1),
    category: z.string().min(1),
    condition: z.enum(['new', 'used']),
    warranty: z.string().min(1),
    date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
    observedAt: z.string().min(10),
    price: z.number().int().nonnegative(),
    stock: z.enum(['in', 'out', 'unknown', 'error']),
    url: z
      .string()
      .url()
      .refine((u) => u.startsWith('https://')),
    policy: z.enum(['reference', 'allowed']),
  })
  .refine((o) => o.price > 0 || o.stock === 'error', {
    message: 'Non-error observation needs positive price',
  })

export function median(values) {
  if (!values.length) return null
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2
}

export function compositeKey(obs) {
  return [obs.market, obs.currency, obs.variantId, obs.condition, obs.warranty].join('|')
}

function buildDailySeries(rows) {
  const byShopDay = new Map()
  for (const obs of rows) {
    const k = obs.shop + '|' + obs.date
    const prev = byShopDay.get(k)
    if (!prev || obs.observedAt >= prev.observedAt) byShopDay.set(k, obs)
  }
  const byDay = new Map()
  for (const obs of byShopDay.values()) {
    if (!byDay.has(obs.date)) byDay.set(obs.date, [])
    byDay.get(obs.date).push(obs)
  }
  return [...byDay.entries()]
    .map(([date, list]) => ({
      date,
      price: Math.round(median(list.map((x) => x.price))),
      shops: [...new Set(list.map((x) => x.shop))],
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

function evaluateGroup(key, rows, nowMs, nowDayMs) {
  const sample = rows[0]
  const validRows = rows.filter((o) => o.stock === 'in' && o.price > 0)
  const latestMs = validRows.length ? Math.max(...validRows.map((o) => Date.parse(o.observedAt))) : null
  const freshWithin48h = latestMs !== null && nowMs - latestMs >= 0 && nowMs - latestMs <= FRESH_MS
  const history = buildDailySeries(validRows)
  const cur = []
  const prev = []
  const activeShops = new Set()
  for (const pt of history) {
    const diffDays = Math.floor((nowDayMs - Date.parse(pt.date)) / DAY_MS)
    if (diffDays >= 0 && diffDays <= 6) {
      cur.push(pt)
      pt.shops.forEach((s) => activeShops.add(s))
    } else if (diffDays >= 7 && diffDays <= 13) {
      prev.push(pt)
      pt.shops.forEach((s) => activeShops.add(s))
    }
  }
  const shops = [...activeShops].sort()
  const scopeLabel =
    shops.length === 1 ? shops[0] : shops.length > 1 ? 'Nhiều cửa hàng (' + shops.length + ')' : sample.shop
  const eligible = cur.length >= 5 && prev.length >= 5 && freshWithin48h
  const medianCurrent = eligible ? Math.round(median(cur.map((x) => x.price))) : null
  const medianPrevious = eligible ? Math.round(median(prev.map((x) => x.price))) : null
  const delta = eligible ? medianCurrent - medianPrevious : null
  const deltaPct = eligible && medianPrevious > 0 ? Number(((delta / medianPrevious) * 100).toFixed(2)) : null
  const reason = eligible ? 'ok' : !freshWithin48h ? 'stale_or_no_stock' : 'insufficient_days'
  return {
    key,
    variantId: sample.variantId,
    name: sample.name,
    category: sample.category,
    market: sample.market,
    currency: sample.currency,
    condition: sample.condition,
    warranty: sample.warranty,
    eligible,
    reason,
    daysCurrent: cur.length,
    daysPrevious: prev.length,
    requiredDays: 5,
    latestObservedAt: latestMs ? new Date(latestMs).toISOString() : null,
    shops,
    scopeLabel,
    medianCurrent,
    medianPrevious,
    delta,
    deltaPct,
    canLabelDiscount: Boolean(eligible && delta < 0),
    history,
  }
}

export function evaluateMovement(observations, nowIso = new Date().toISOString()) {
  const nowMs = Date.parse(nowIso)
  const nowDayMs = Date.parse(nowIso.slice(0, 10))
  const groups = new Map()
  for (const raw of observations) {
    const obs = observationSchema.parse(raw)
    const key = compositeKey(obs)
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(obs)
  }
  return [...groups.entries()].map(([key, rows]) => evaluateGroup(key, rows, nowMs, nowDayMs))
}

export function summarizeVnMarket(observations = [], nowIso = new Date().toISOString()) {
  const vnRows = observations.filter((o) => o.market === 'VN')
  const results = evaluateMovement(vnRows, nowIso)
  const days = [...new Set(vnRows.map((o) => o.date))].sort()
  const shops = [...new Set(vnRows.map((o) => o.shop))].sort()
  const latestByVariant = {}
  for (const raw of vnRows) {
    const prev = latestByVariant[raw.variantId]
    if (!prev || raw.observedAt >= prev.observedAt) {
      latestByVariant[raw.variantId] = {
        price: raw.price,
        date: raw.date,
        observedAt: raw.observedAt,
        stock: raw.stock,
        shop: raw.shop,
        url: raw.url,
      }
    }
  }
  return {
    trackedCount: new Set(vnRows.map((o) => o.variantId)).size,
    observedDays: days.length,
    targetDays: 14,
    latestDate: days.at(-1) || null,
    shops,
    referenceOnlyNotice: true,
    eligibleMovements: results.filter((r) => r.eligible),
    pendingCount: results.filter((r) => !r.eligible).length,
    latestByVariant,
  }
}
