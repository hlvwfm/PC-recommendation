import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { evaluateMovement, median, observationSchema, summarizeVnMarket } from '../app/market.js'
import { collectBatch, isAllowedUrl, parseProductLd, parseRobots } from '../app/collect.js'
import { loadPins, reconcilePins, togglePin } from '../public/watchlist.js'

const base = {
  market: 'VN',
  currency: 'VND',
  shop: 'GearVN',
  variantId: 'ssd:test-1tb',
  name: 'SSD 1TB',
  category: 'ssd',
  condition: 'new',
  warranty: 'Chính hãng VN',
  stock: 'in',
  url: 'https://gearvn.com/products/test-1tb',
  policy: 'reference',
}

function series(prices, startDay = 1) {
  return prices.map((price, i) => {
    const d = String(startDay + i).padStart(2, '0')
    return { ...base, date: '2026-12-' + d, observedAt: '2026-12-' + d + 'T10:00:00Z', price }
  })
}

test('median and 14-day movement gate enforce freshness, window counts and scope label', () => {
  assert.equal(median([3, 1, 2]), 2)
  assert.equal(median([1, 2, 3, 4]), 2.5)
  const rows = series([200, 200, 200, 200, 200, 200, 200, 180, 180, 180, 180, 180, 180, 180], 14)
  const [res] = evaluateMovement(rows, '2026-12-27T12:00:00Z')
  assert.equal(res.eligible, true)
  assert.equal(res.medianPrevious, 200)
  assert.equal(res.medianCurrent, 180)
  assert.equal(res.delta, -20)
  assert.equal(res.deltaPct, -10)
  assert.equal(res.canLabelDiscount, true)
  assert.equal(res.scopeLabel, 'GearVN')

  const multi = [...rows, { ...rows[13], shop: 'StoreB', price: 180 }]
  assert.equal(evaluateMovement(multi, '2026-12-27T12:00:00Z')[0].scopeLabel, 'Nhiều cửa hàng (2)')
  assert.equal(evaluateMovement(rows, '2026-12-30T12:00:00Z')[0].eligible, false)
  const shortRows = [...rows.slice(0, 4), ...rows.slice(7)]
  assert.equal(evaluateMovement(shortRows, '2026-12-27T12:00:00Z')[0].eligible, false)
  const outOnly = rows.map((r, i) => (i >= 10 ? { ...r, stock: 'out' } : r))
  assert.equal(evaluateMovement(outOnly, '2026-12-27T12:00:00Z')[0].eligible, false)
  const upRows = series([180, 180, 180, 180, 180, 180, 180, 200, 200, 200, 200, 200, 200, 200], 14)
  assert.equal(evaluateMovement(upRows, '2026-12-27T12:00:00Z')[0].canLabelDiscount, false)
})

test('composite key isolates condition, warranty, currency and variantId', () => {
  const rows = [
    ...series([100], 20),
    { ...base, variantId: 'ram:16g', date: '2026-12-20', observedAt: '2026-12-20T10:00:00Z', price: 100 },
    { ...base, condition: 'used', date: '2026-12-20', observedAt: '2026-12-20T10:00:00Z', price: 80 },
    { ...base, warranty: 'Xách tay', date: '2026-12-20', observedAt: '2026-12-20T10:00:00Z', price: 90 },
    {
      ...base,
      market: 'US',
      currency: 'USD',
      date: '2026-12-20',
      observedAt: '2026-12-20T10:00:00Z',
      price: 50,
    },
  ]
  assert.equal(evaluateMovement(rows, '2026-12-20T12:00:00Z').length, 5)
})

test('collector enforces allowlist, robots policy, JSON-LD parsing and preserves history', async () => {
  assert.equal(isAllowedUrl('https://gearvn.com/products/x'), true)
  assert.equal(isAllowedUrl('https://hacom.vn/products/x'), false)
  assert.equal(isAllowedUrl('https://phongvu.vn/products/x'), false)
  assert.equal(isAllowedUrl('https://memoryzone.com.vn/products/x'), false)
  assert.equal(isAllowedUrl('https://nguyencongpc.vn/products/x'), false)
  assert.equal(isAllowedUrl('http://gearvn.com/products/x'), false)
  const robots = parseRobots('User-agent: *\nContent-Signal: search=yes,ai-train=no,use=reference\nAllow: /')
  assert.equal(robots.allowed, true)
  assert.equal(robots.referenceOnly, true)
  const ld = (price, cur, avail) =>
    `<script type="application/ld+json">${JSON.stringify({ '@type': 'Product', name: 'X', offers: { price, priceCurrency: cur, availability: avail } })}</script>`
  assert.equal(parseProductLd(ld(1500000, 'VND', 'https://schema.org/InStock')).stock, 'in')
  assert.equal(parseProductLd(ld(1500000, 'VND', 'https://schema.org/OutOfStock')).stock, 'out')
  assert.equal(parseProductLd(ld(100, 'USD', 'https://schema.org/InStock')), null)
  assert.equal(parseProductLd('<script type="application/ld+json">{bad</script>'), null)

  const prior = [{ ...base, date: '2026-12-26', observedAt: '2026-12-26T08:00:00Z', price: 1200000 }]
  const mockFetch = async (url) =>
    url.endsWith('robots.txt')
      ? { ok: true, text: async () => 'User-agent: *\nContent-Signal: use=reference\nAllow: /' }
      : { ok: false, text: async () => '' }
  const out = await collectBatch([base], {
    fetchFn: mockFetch,
    delayMs: 0,
    nowIso: '2026-12-27T08:00:00Z',
    existing: prior,
  })
  assert.equal(out.length, 2)
  assert.equal(out[0].price, 1200000)
  assert.equal(out[1].stock, 'error')
})

test('watchlist pins and reconciles price diffs with fake storage', () => {
  const map = new Map()
  const storage = { getItem: (k) => map.get(k) ?? null, setItem: (k, v) => map.set(k, v) }
  assert.equal(togglePin({ ...base, price: 1000, date: '2026-12-26' }, storage), true)
  const pins = loadPins(storage)
  assert.equal(pins.length, 1)
  assert.equal(
    reconcilePins(pins, { [base.variantId]: { price: 900, date: '2026-12-27', stock: 'in' } })[0].status,
    'down',
  )
  assert.equal(
    reconcilePins(pins, { [base.variantId]: { price: 1100, date: '2026-12-27', stock: 'in' } })[0].status,
    'up',
  )
  assert.equal(
    reconcilePins(pins, { [base.variantId]: { price: 1000, date: '2026-12-27', stock: 'in' } })[0].status,
    'unchanged',
  )
  assert.equal(reconcilePins(pins, {})[0].status, 'unknown')
  assert.equal(togglePin(base, storage), false)
  assert.equal(loadPins(storage).length, 0)
})

test('collected VN snapshot conforms to observation schema if present', async () => {
  let rows = []
  try {
    rows = JSON.parse(await readFile(new URL('../data/prices-vn.json', import.meta.url), 'utf8'))
  } catch {
    rows = []
  }
  for (const r of rows) observationSchema.parse(r)
  const summary = summarizeVnMarket(rows)
  assert.equal(summary.referenceOnlyNotice, true)
})
