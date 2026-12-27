import test from 'node:test'
import assert from 'node:assert/strict'
import { catalog, quote } from '../app/engine.js'
import { changes, stores } from '../public/buyer.js'

test('changed lines explain every dong in either direction', () => {
  for (const build of catalog) {
    assert.deepEqual(changes(build, build), [])
    for (const other of catalog.filter((row) => row.use === build.use)) {
      const delta = changes(build, other).reduce((sum, row) => sum + row.delta, 0)
      assert.equal(delta, build.total - other.total)
    }
  }
})

test('store groups account for each item exactly once, including quantities', () => {
  for (const build of catalog) {
    const groups = stores(build)
    assert.equal(
      groups.reduce((sum, g) => sum + g.total, 0),
      build.total,
    )
    const items = groups.flatMap((g) => g.parts)
    assert.equal(items.length, build.parts.length)
    assert(build.parts.every((p) => items.includes(p)))
    assert(groups.every((g) => g.parts.every((p) => p.shop === g.shop)))
  }
  assert.equal(stores({ parts: [{ price: 250, quantity: 2, shop: 'A' }] })[0].total, 500)
})

test('no-match recovery keeps workload and memory and requires a new budget', () => {
  const input = { use: 'Gaming AAA', budget: 1e6, ram: 32, priority: 'value' }
  const result = quote(input)
  assert.deepEqual(result.options, [])
  assert.equal(result.input.budget, 1e6)
  assert(result.minimum > input.budget)
  assert.equal(quote({ ...input, budget: result.minimum - 1 }).options.length, 0)
  assert.equal(quote({ ...input, budget: result.minimum }).options[0].total, result.minimum)
  assert.equal(quote({ ...input, ram: 128 }).minimum, null)
  assert.equal(quote(input, [{ ...catalog[0], status: 'incompatible' }]).minimum, null)
})
