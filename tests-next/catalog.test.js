import test from 'node:test'
import assert from 'node:assert/strict'
import { summarizeDiscovery, variantId } from '../app/catalog.js'
import { catalog, uses } from '../app/engine.js'

test('discovery summarizes all 5 workloads matching snapshot bounds', () => {
  const data = summarizeDiscovery()
  assert.equal(data.workloads.length, uses.length)
  assert(data.snapshotDates.from && data.snapshotDates.to)
  for (const w of data.workloads) {
    const builds = catalog.filter((b) => b.use === w.use)
    assert.equal(w.count, builds.length)
    assert.equal(w.minTotal, Math.min(...builds.map((b) => b.total)))
    assert.equal(w.maxTotal, Math.max(...builds.map((b) => b.total)))
    assert(w.ramOptions.length > 0 && w.starterPrompt.length <= 300)
  }
})

test('comparisons reconcile exact deltas and stay non-fabricated', () => {
  const { comparisons } = summarizeDiscovery()
  assert.equal(comparisons.length, 3)
  for (const item of comparisons) {
    assert.equal(item.delta, item.rightTotal - item.leftTotal)
    assert(item.rightTotal > item.leftTotal)
    assert(item.changedCount > 0)
    assert(item.highlights.length > 0)
  }
  assert.equal(comparisons[0].leftTotal, 14998000)
  assert.equal(comparisons[0].rightTotal, 19018000)
})

test('GPU and CPU explorer entries are deduplicated with valid metadata', () => {
  const { hardware } = summarizeDiscovery()
  assert.equal(hardware.gpu.length, 16)
  assert.equal(hardware.cpu.length, 19)
  for (const group of [hardware.gpu, hardware.cpu]) {
    assert.equal(new Set(group.map((p) => p.url)).size, group.length)
    for (const item of group) {
      assert(item.variantId.startsWith(item.category + ':'))
      assert(item.url.startsWith('https://'))
      assert(item.price > 0)
      assert(item.minBuildTotal >= item.price)
      assert(item.workloads.length > 0)
    }
  }
  assert(
    variantId({
      category: 'gpu',
      name: 'RTX 4070 SUPER 12GB',
      url: 'https://x.test/rtx-4070-super-12g',
      vram: 12,
    }).startsWith('gpu:'),
  )
})
