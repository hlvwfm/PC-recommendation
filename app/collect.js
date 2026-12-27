import { readFile, writeFile } from 'node:fs/promises'
import { pathToFileURL } from 'node:url'
import { observationSchema } from './market.js'

export const ALLOWED_HOSTS = new Set(['gearvn.com'])
const UA = 'Mozilla/5.0 (compatible; RapPricePilot/0.1; reference-only)'

export function isAllowedUrl(url) {
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'https:' && ALLOWED_HOSTS.has(parsed.hostname.toLowerCase())
  } catch {
    return false
  }
}

export function parseRobots(text) {
  const lines = String(text || '').split(/\r?\n/)
  let active = false
  let allowed = true
  const signals = {}
  for (const raw of lines) {
    const line = raw.split('#')[0].trim()
    if (!line) continue
    const [key, ...rest] = line.split(':')
    const name = key.trim().toLowerCase()
    const val = rest.join(':').trim()
    if (name === 'user-agent') {
      active = val === '*'
    } else if (active) {
      if (name === 'disallow' && val === '/') allowed = false
      if (name === 'content-signal') {
        for (const pair of val.split(',')) {
          const [sk, sv] = pair.split('=').map((s) => s.trim().toLowerCase())
          if (sk && sv) signals[sk] = sv
        }
      }
    }
  }
  return {
    allowed,
    signals,
    referenceOnly: signals.use === 'reference' || signals['ai-train'] === 'no',
  }
}

function mapStock(availability) {
  const s = String(availability || '').toLowerCase()
  if (s.includes('instock')) return 'in'
  if (s.includes('outofstock') || s.includes('soldout')) return 'out'
  return 'unknown'
}

export function parseProductLd(html) {
  const regex = /<script[^>]+type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi
  let match
  while ((match = regex.exec(String(html || '')))) {
    try {
      const data = JSON.parse(match[1].trim())
      const list = Array.isArray(data) ? data : [data]
      const product = list.find((item) => item && item['@type'] === 'Product')
      if (!product) continue
      const offers = Array.isArray(product.offers) ? product.offers[0] : product.offers
      if (!offers) return null
      const currency = String(offers.priceCurrency || '').toUpperCase()
      const price = Math.round(Number(offers.price ?? offers.lowPrice ?? 0))
      if (currency !== 'VND' || !(price > 0)) return null
      return {
        name: product.name || '',
        sku: product.sku || null,
        price,
        currency,
        stock: mapStock(offers.availability),
      }
    } catch {
      continue
    }
  }
  return null
}

export async function collectBatch(
  watchlist,
  { fetchFn = fetch, delayMs = 1200, nowIso = new Date().toISOString(), existing = [] } = {},
) {
  const date = nowIso.slice(0, 10)
  const items = watchlist.slice(0, 10)
  const robotsRes = await fetchFn('https://gearvn.com/robots.txt', { headers: { 'User-Agent': UA } })
  const robots = parseRobots(robotsRes.ok ? await robotsRes.text() : '')
  if (!robots.allowed) throw Error('Blocked by robots.txt')
  const fresh = []
  for (let i = 0; i < items.length; i++) {
    const item = items[i]
    if (!isAllowedUrl(item.url)) continue
    if (i > 0 && delayMs > 0) await new Promise((r) => setTimeout(r, delayMs))
    let entry
    try {
      const res = await fetchFn(item.url, { headers: { 'User-Agent': UA } })
      const parsed = res.ok ? parseProductLd(await res.text()) : null
      if (!parsed) throw Error('Unparsed product')
      entry = {
        ...item,
        name: item.name || parsed.name,
        price: parsed.price,
        stock: parsed.stock,
        date,
        observedAt: nowIso,
        policy: robots.referenceOnly ? 'reference' : item.policy || 'reference',
      }
    } catch {
      entry = { ...item, price: 0, stock: 'error', date, observedAt: nowIso, policy: 'reference' }
    }
    fresh.push(observationSchema.parse(entry))
  }
  const merged = new Map()
  for (const obs of [...existing, ...fresh]) merged.set(obs.variantId + '|' + obs.shop + '|' + obs.date, obs)
  return [...merged.values()].sort(
    (a, b) => a.date.localeCompare(b.date) || a.variantId.localeCompare(b.variantId),
  )
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const watchlist = JSON.parse(await readFile(new URL('../data/watchlist-vn.json', import.meta.url), 'utf8'))
  let existing = []
  try {
    existing = JSON.parse(await readFile(new URL('../data/prices-vn.json', import.meta.url), 'utf8'))
  } catch {
    existing = []
  }
  const updated = await collectBatch(watchlist, { existing })
  await writeFile(new URL('../data/prices-vn.json', import.meta.url), JSON.stringify(updated, null, 2) + '\n')
  const ok = updated.filter((o) => o.stock !== 'error').length
  console.log('Collected:', updated.length, 'rows (valid:', ok, ')')
}
