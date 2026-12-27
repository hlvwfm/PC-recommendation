import test from 'node:test'
import assert from 'node:assert/strict'
import { checked, current, stories } from '../public/editorial.js'
import { select } from '../app/engine.js'

test('dated sources, unique stories and supported actions', () => {
  assert.equal(new Set(stories.map((s) => s.id)).size, stories.length)
  for (const s of stories) {
    assert(s.source && s.text && s.title && s.date <= checked)
    assert.equal(new Date(s.date).toISOString().slice(0, 10), s.date)
    assert(new URL(s.url).protocol === 'https:')
    assert(['guide', 'news', 'survey'].includes(s.kind))
    if (s.kind === 'guide') assert(s.image && s.prompt.length <= 300)
    if (s.kind === 'survey')
      for (const row of s.rows) assert(row.share > 0 && row.share <= 100 && Number.isFinite(row.change))
  }
})
test('future and expired content stays off the homepage', () => {
  const items = ['news', 'survey', 'guide'].map((kind) => ({ kind, date: '2026-01-01' }))
  assert.deepEqual(current(items, '2025-12-31'), [])
  assert.deepEqual(current(items, '2026-01-15'), items.slice(1))
  assert.deepEqual(current(items, '2026-03-02'), items.slice(2))
  assert.deepEqual(current(items, '2026-04-01'), [])
})
test('sampled upgrade reconciles with both actual quotes', () => {
  const [a, b] = select({ use: 'Gaming AAA', budget: 20000000, ram: 0, priority: 'value' })
  const ssd = (build) => build.parts.find((p) => p.category === 'ssd')
  assert.deepEqual([a.total, b.total, b.total - a.total], [14998000, 19018000, 4020000])
  assert.deepEqual([ssd(a).capacity, ssd(b).capacity, ssd(b).price - ssd(a).price], [256, 2048, 2200000])
})
