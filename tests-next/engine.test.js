import test from 'node:test'
import assert from 'node:assert/strict'
import { catalog, select, valid, intent } from '../app/engine.js'
import { decode } from '../app/model.js'

const query = { use: 'Gaming AAA', budget: 20e6, ram: 16, priority: 'value' }
test('all quotes reconcile with eight distinct parts', () => {
  assert(catalog.length > 0)
  for (const build of catalog) assert(valid(build))
})
test('rejects invalid totals, conflicts, missing and unavailable parts', () => {
  const build = catalog[0]
  assert(!valid({ ...build, total: 0 }))
  assert(!valid({ ...build, status: 'incompatible' }))
  assert(!valid({ ...build, parts: build.parts.slice(1) }))
  const copy = structuredClone(build)
  copy.parts[0].stock = 'out'
  assert(!valid(copy))
})
test('honors cap, use and RAM and refuses impossible requests', () => {
  assert.deepEqual(select({ ...query, budget: 1 }), [])
  assert.deepEqual(select({ ...query, ram: 256 }), [])
  const options = select(query)
  assert(options.length > 0)
  for (const b of options) {
    assert(b.total <= query.budget)
    assert.equal(b.use, query.use)
    const ram = b.parts.find((p) => p.category === 'ram')
    assert(ram.capacity * ram.quantity >= query.ram)
  }
  assert.equal(select({ ...query, budget: options[0].total }, [options[0]]).length, 1)
})
test('strict model response contract', () => {
  const output = JSON.stringify({ type: 'text', part: { text: JSON.stringify(query) } })
  assert.deepEqual(decode(output), query)
  assert.throws(() => decode('invalid'))
  assert.throws(() => intent.parse({ ...query, command: 'bad' }))
  assert.throws(() => intent.parse({ ...query, budget: -1 }))
})
test('value and speed choose different justified quotes for the demo', () => {
  const input = { ...query, ram: 0 }
  const [value, fast] = select(input)
  assert(value.total < fast.total)
  assert(value.score >= 0.85 * fast.score)
  assert.equal(select({ ...input, priority: 'speed' })[0], fast)
})
test('ambiguous model replies require clarification', () => {
  const question = 'Ngân sách của bạn là bao nhiêu?'
  const message = JSON.stringify({ type: 'text', part: { text: JSON.stringify({ question }) } })
  assert.deepEqual(decode(message), { question })
})
