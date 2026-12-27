import test from 'node:test'
import assert from 'node:assert/strict'
import { checked, current, fallbackGuide, stories, validateStories } from '../public/editorial.js'
import { intent, select } from '../app/engine.js'
import { filterHardwareItems, parseRss, toDraftCard } from '../app/feeds.js'

test('dated sources, unique stories and strict editorial validation', () => {
  assert.equal(validateStories(stories, { checkedDate: checked, intentSchema: intent }), true)
  assert.throws(() => validateStories([stories[0], stories[0]], { checkedDate: checked }))
  assert.throws(() =>
    validateStories([{ ...stories[0], url: 'http://example.com' }], { checkedDate: checked }),
  )
  assert.throws(() =>
    validateStories([{ ...stories[0], date: '2026-12-28', checked: '2026-12-27' }], { checkedDate: checked }),
  )
  assert.throws(() => validateStories([{ ...stories[0], checked: '2026-12-28' }], { checkedDate: checked }))
  assert.throws(() => validateStories([{ ...stories[0], prompt: 'a'.repeat(301) }], { checkedDate: checked }))
  assert.throws(() =>
    validateStories(
      [{ ...stories[0], intent: { use: 'Gaming AAA', budget: -5, ram: 0, priority: 'value' } }],
      {
        checkedDate: checked,
        intentSchema: intent,
      },
    ),
  )
  assert.throws(() =>
    validateStories([{ ...stories[0], text: 'Giá khoảng $500 USD' }], { checkedDate: checked }),
  )
  assert.throws(() =>
    validateStories([{ ...stories[0], discountClaim: true, variantId: 'gpu:x' }], {
      checkedDate: checked,
      movements: [],
    }),
  )
  assert.equal(
    validateStories([{ ...stories[0], discountClaim: true, variantId: 'gpu:x' }], {
      checkedDate: checked,
      movements: [{ variantId: 'gpu:x', eligible: true, canLabelDiscount: true }],
    }),
    true,
  )
})
test('future and expired content stays off the homepage, including all expired', () => {
  const items = ['news', 'survey', 'guide'].map((kind) => ({ kind, date: '2026-01-01' }))
  assert.deepEqual(current(items, '2025-12-31'), [])
  assert.deepEqual(current(items, '2026-01-15'), items.slice(1))
  assert.deepEqual(current(items, '2026-03-02'), items.slice(2))
  assert.deepEqual(current(items, '2026-04-01'), [])
  assert.deepEqual(current(stories, '2027-06-01'), [])
  assert(fallbackGuide.items.length >= 3)
  assert(new URL(fallbackGuide.url).protocol === 'https:')
})
test('sampled upgrade reconciles with both actual quotes', () => {
  const [a, b] = select({ use: 'Gaming AAA', budget: 20000000, ram: 0, priority: 'value' })
  const ssd = (build) => build.parts.find((p) => p.category === 'ssd')
  assert.deepEqual([a.total, b.total, b.total - a.total], [14998000, 19018000, 4020000])
  assert.deepEqual([ssd(a).capacity, ssd(b).capacity, ssd(b).price - ssd(a).price], [256, 2048, 2200000])
})
test('RSS parser filters PC hardware and creates human-review draft cards', () => {
  const xml = `<?xml version="1.0"?><rss><channel>
    <item><title><![CDATA[NVIDIA ra mắt RTX 5090 mới]]></title><link>https://vnexpress.net/rtx.html</link><pubDate>Sun, 27 Dec 2026 06:00:00 +0000</pubDate><description><![CDATA[<a href="x"><img src="y"/></a>Card đồ họa mới]]></description></item>
    <item><title>Thời tiết hôm nay nắng đẹp</title><link>https://vnexpress.net/weather.html</link><pubDate>Sun, 27 Dec 2026 06:00:00 +0000</pubDate><description>Dự báo thời tiết</description></item>
  </channel></rss>`
  const parsed = parseRss(xml)
  assert.equal(parsed.length, 2)
  const filtered = filterHardwareItems(parsed)
  assert.equal(filtered.length, 1)
  const draft = toDraftCard(filtered[0], '2026-12-27')
  assert.equal(draft.needsHumanReview, true)
  assert.equal(draft.kind, 'news')
  assert.equal(draft.date, '2026-12-27')
})
