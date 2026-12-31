import assert from 'node:assert/strict'
import { test } from 'node:test'
import { movePart } from './partRange.js'

test('a part can be narrowed from both ends', () => {
  assert.deepEqual(movePart({ from: 0, to: 10.1 }, 'from', 2.3, 10.1), { from: 2.3, to: 10.1 })
  assert.deepEqual(movePart({ from: 2.3, to: 10.1 }, 'to', 8.5, 10.1), { from: 2.3, to: 8.5 })
})

test('a part never gets shorter than 5 seconds', () => {
  assert.deepEqual(movePart({ from: 0, to: 6 }, 'from', 4, 10.1), { from: 4, to: 9 })
  assert.deepEqual(movePart({ from: 4, to: 10.1 }, 'to', 6, 10.1), { from: 1, to: 6 })
})

test('a part stays inside the clip', () => {
  assert.deepEqual(movePart({ from: 0, to: 10.1 }, 'from', 9, 10.1), { from: 5.1, to: 10.1 })
  assert.deepEqual(movePart({ from: 3, to: 10.1 }, 'to', 1, 10.1), { from: 0, to: 5 })
})
