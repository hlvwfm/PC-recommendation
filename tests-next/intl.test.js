import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { summarizeDiscovery } from '../app/catalog.js'
import { catalog, select } from '../app/engine.js'
import { evaluateIntlGate, matchInternationalSku, parseGpuIdentity } from '../app/intl.js'

const offerBase = {
  market: 'US',
  currency: 'USD',
  price: 599,
  date: '2026-12-27',
  url: 'https://www.bestbuy.com/site/example/12345.p',
  disclaimer: 'USD reference only',
}

test('parses identity for all 16 real GPUs in snapshot', () => {
  const { gpu } = summarizeDiscovery().hardware
  assert.equal(gpu.length, 16)
  for (const item of gpu) {
    const id = parseGpuIdentity(item.name, item.vram)
    assert(id.chip, 'Missing chip for ' + item.name)
    assert(id.vramGb > 0, 'Missing VRAM for ' + item.name)
  }
})

test('international matcher enforces exact chip, VRAM and currency', () => {
  const vn = {
    variantId: 'gpu:rtx-4070-super-12g',
    name: 'MSI RTX 4070 SUPER 12GB GDDR6X',
    vram: 12,
    identity: parseGpuIdentity('MSI RTX 4070 SUPER 12GB GDDR6X (RTX4070S-12G)', 12),
  }
  assert.equal(
    matchInternationalSku(vn, { ...offerBase, name: 'MSI GeForce RTX 4070 SUPER 12GB', mpn: 'RTX4070S-12G' })
      .method,
    'mpn',
  )
  assert.equal(
    matchInternationalSku(vn, { ...offerBase, name: 'PNY GeForce RTX 4070 SUPER 12GB' }).method,
    'model_vram',
  )
  assert.equal(matchInternationalSku(vn, { ...offerBase, name: 'RTX 4070 SUPER 16GB' }).matched, false)
  assert.equal(matchInternationalSku(vn, { ...offerBase, name: 'RTX 4070 12GB' }).matched, false)
  assert.equal(
    matchInternationalSku(vn, { ...offerBase, name: 'RTX 4070 SUPER 12GB', currency: 'VND' }).matched,
    false,
  )
  const rx = {
    variantId: 'gpu:rx-9070-xt-16g',
    name: 'Gigabyte Radeon RX 9070 XT 16G',
    vram: 16,
  }
  assert.equal(matchInternationalSku(rx, { ...offerBase, name: 'Gigabyte RX 9070 16GB' }).matched, false)
})

test('8/10 gate keeps US section closed below threshold and isolates markets', async () => {
  const targets = Array.from({ length: 10 }, (_, i) => ({ variantId: 'gpu:' + i }))
  const makeMatch = (i) => ({ matched: true, vnVariantId: 'gpu:' + i, usOffer: offerBase })
  const seven = evaluateIntlGate(
    targets,
    Array.from({ length: 7 }, (_, i) => makeMatch(i)),
  )
  assert.equal(seven.enabled, false)
  assert.deepEqual(seven.items, [])
  const eight = evaluateIntlGate(
    targets,
    Array.from({ length: 8 }, (_, i) => makeMatch(i)),
  )
  assert.equal(eight.enabled, true)
  assert.equal(eight.items.length, 8)
  assert(eight.disclaimer.includes('USD'))

  const pilot = JSON.parse(await readFile(new URL('../data/intl-gpu-pilot.json', import.meta.url), 'utf8'))
  const ref = JSON.parse(await readFile(new URL('../data/intl-us-ref.json', import.meta.url), 'utf8'))
  assert.equal(pilot.length, 10)
  assert.equal(evaluateIntlGate(pilot, ref.matches).enabled, false)
  assert(catalog.every((b) => b.parts.every((p) => p.price >= 10000)))
  assert(
    select({ use: 'Gaming AAA', budget: 20e6, ram: 16, priority: 'value' }).every((b) => b.total <= 20e6),
  )
})
