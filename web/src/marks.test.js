import assert from 'node:assert/strict'
import { test } from 'node:test'
import { applyLimits, parseChoices, roundedDown, strengths, withChoice } from './marks.js'

const STANDARD = { match_limit: 0.62, least_effect: 0.25, strong_effect: 0.6, most_marked: 6 }

test('marks by the share of the strongest effect', () => {
  assert.deepEqual(strengths([1, 0.7, 0.4, 0.1], STANDARD), [2, 2, 1, 0])
  assert.deepEqual(strengths([0.25, 0.6, 1], STANDARD), [1, 2, 2])
  assert.deepEqual(strengths([0, 0], STANDARD), [0, 0])
  assert.deepEqual(strengths([], STANDARD), [])
})

test('marks the strongest ones, up to the limit', () => {
  const marked = strengths(Array(20).fill(1), STANDARD)
  assert.equal(marked.filter(Boolean).length, 6)
  assert.deepEqual(strengths([0.3, 1, 0.5], { ...STANDARD, most_marked: 2 }), [0, 2, 1])
})

test('never marks a sentence without an effect', () => {
  assert.deepEqual(strengths([1, 0, 0.06], { ...STANDARD, least_effect: 0 }), [2, 0, 1])
})

test('a job sentence leads to the closest one only from the limit on', () => {
  const explained = {
    job: [
      { text: 'a', compared: true, nearest: 1, similarity: 0.62 },
      { text: 'b', compared: true, nearest: 0, similarity: 0.619 },
      { text: 'c:', compared: false, nearest: null, similarity: null },
    ],
    passages: [
      { text: 'x', effect: 1, match: 0 },
      { text: 'y', effect: 0.1, match: 1 },
    ],
  }
  const standard = applyLimits(explained, STANDARD)
  assert.deepEqual(
    standard.job.map(({ nearest }) => nearest),
    [1, null, undefined],
  )
  assert.deepEqual(standard.passages, [
    { text: 'x', strength: 2, match: 0 },
    { text: 'y', strength: 0, match: null },
  ])
  const lower = applyLimits(explained, { ...STANDARD, match_limit: 0.6, least_effect: 0.1 })
  assert.equal(lower.job[1].nearest, 0)
  assert.deepEqual(lower.passages[1], { text: 'y', strength: 1, match: 1 })
})

test('ignores stored choices that are broken or out of range', () => {
  for (const text of [null, '', '{', 'null', '5', '[1]', '{"match_limit":"0.5"}'])
    assert.deepEqual(parseChoices(text), {})
  assert.deepEqual(
    parseChoices('{"match_limit":0.5,"least_effect":9,"most_marked":2.5,"toString":1}'),
    { match_limit: 0.5 },
  )
})

test('keeps only choices that differ from the standard', () => {
  const choices = withChoice({ most_marked: 3 }, STANDARD, 'match_limit', 0.5)
  assert.deepEqual(choices, { most_marked: 3, match_limit: 0.5 })
  assert.deepEqual(withChoice(choices, STANDARD, 'match_limit', 0.62), { most_marked: 3 })
})

test('rounds down', () => {
  assert.deepEqual([0.6199, 0.62, 0.58, 0.29].map(roundedDown), ['0.61', '0.62', '0.58', '0.29'])
})
