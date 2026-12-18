import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { money, summary } from './model.ts'

describe('billing presentation', () => {
  it('does not invent zero for missing data', () => {
    assert.deepEqual(summary({ start: '2025-01-01', end: '2025-02-01', metric: 'UnblendedCost', complete: false, periods: [] }), [])
    assert.equal(money('invalid', 'USD'), 'Unavailable')
  })
  it('keeps currency and estimated flag', () => {
    const periods = [{ start: '2025-01-01', end: '2025-02-01', estimated: true, groups: [], totals: { USD: '3.12', EUR: '2.00' } }]
    assert.equal(summary({ start: '2025-01-01', end: '2025-02-01', metric: 'UnblendedCost', complete: true, periods }).length, 2)
    assert.equal(money('3.12', 'USD'), '$3.12')
  })
})
