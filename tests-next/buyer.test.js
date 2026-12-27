import test from 'node:test'
import assert from 'node:assert/strict'
import { catalog } from '../app/engine.js'
import { changes } from '../public/buyer.js'

test('changed lines explain every dong in either direction', () => {
  for (const build of catalog) {
    assert.deepEqual(changes(build, build), [])
    for (const other of catalog.filter((row) => row.use === build.use)) {
      const delta = changes(build, other).reduce((sum, row) => sum + row.delta, 0)
      assert.equal(delta, build.total - other.total)
    }
  }
})
