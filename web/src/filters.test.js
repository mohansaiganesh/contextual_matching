import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  addDrafts,
  addKeywords,
  checklist,
  checkText,
  hasFilters,
  MAX_KEYWORDS,
  NO_DRAFTS,
  NO_FILTERS,
  rankedBy,
  removeKeyword,
  splitRows,
} from './filters.js'

const FITS = { missing: [], lacking: [], excluded: [] }

test('adds keywords once, in the order they were typed', () => {
  const filters = addKeywords(NO_FILTERS, 'must', ' Python,  project   manager, python, ,')
  assert.deepEqual(filters, { must: ['Python', 'project manager'], nice: [], exclude: [] })
  assert.ok(hasFilters(filters))
  assert.ok(!hasFilters(NO_FILTERS))
  // The same object, so that nothing is ranked again.
  assert.equal(addKeywords(filters, 'must', 'PYTHON, '), filters)
  assert.deepEqual(removeKeyword(filters, 'must', 'Python').must, ['project manager'])
})

test('keeps the limits of the API', () => {
  const many = Array.from({ length: 30 }, (_, index) => `k${index}`).join(',')
  assert.equal(addKeywords(NO_FILTERS, 'nice', many).nice.length, MAX_KEYWORDS)
  assert.equal(addKeywords(NO_FILTERS, 'nice', 'x'.repeat(200)).nice[0].length, 100)
})

test('adds what was typed but not entered', () => {
  const drafts = { ...NO_DRAFTS, must: 'SQL', exclude: 'intern' }
  assert.deepEqual(addDrafts(NO_FILTERS, drafts), { must: ['SQL'], nice: [], exclude: ['intern'] })
  assert.equal(addDrafts(NO_FILTERS, NO_DRAFTS), NO_FILTERS)
})

test('ranks by the wanted keywords when there is no job description', () => {
  const filters = { must: ['Java or Kotlin'], nice: ['AWS'], exclude: ['intern'] }
  assert.equal(rankedBy(' \n', filters), 'Java or Kotlin, AWS')
  assert.equal(rankedBy('A job', filters), 'A job')
  assert.equal(rankedBy('', { ...NO_FILTERS, exclude: ['intern'] }), '')
})

test('says what a resume lacks', () => {
  const filters = { must: ['Python', 'SQL'], nice: ['AWS', 'Docker', 'Git'], exclude: ['intern'] }
  assert.equal(checkText(FITS, filters), 'Has every nice-to-have')
  assert.equal(
    checkText({ ...FITS, lacking: ['Docker'] }, filters),
    '2 of 3 nice-to-haves, missing Docker',
  )
  assert.equal(
    checkText({ ...FITS, lacking: ['AWS'] }, { ...filters, nice: ['AWS'] }),
    '0 of 1 nice-to-have, missing AWS',
  )
  // Why it is left out matters more than the nice-to-haves.
  assert.equal(
    checkText({ missing: ['SQL'], lacking: ['AWS'], excluded: ['intern'] }, filters),
    'Missing SQL. Has intern',
  )
  assert.equal(checkText(FITS, { ...filters, nice: [] }), '')
  assert.equal(checkText(null, filters), '')
})

test('splits the rows and numbers each list from 1', () => {
  const row = (name, check, result = {}) => ({ name, check, result, position: 9 })
  const rows = [
    row('a', { ...FITS, missing: ['SQL'] }),
    row('b', { ...FITS, lacking: ['AWS'] }),
    row('c', { ...FITS, excluded: ['intern'] }),
    row('d', FITS),
    { ...row('broken', null, null), position: null },
  ]
  const places = (split) => split.rows.map(({ name, position }) => [name, position])
  const fitting = splitRows(rows, false)
  assert.deepEqual(places(fitting), [
    ['b', 1],
    ['d', 2],
    ['broken', null],
  ])
  assert.deepEqual([fitting.shown, fitting.hidden], [2, 2])
  const left = splitRows(rows, true)
  assert.deepEqual(places(left), [
    ['a', 1],
    ['c', 2],
  ])
  assert.deepEqual([left.shown, left.hidden], [2, 2])
  const unfiltered = splitRows([row('a', null)], false)
  assert.deepEqual([unfiltered.shown, unfiltered.hidden], [1, 0])
})

test('lists every keyword as found or missing', () => {
  const filters = { must: ['Python', 'SQL'], nice: [], exclude: ['intern'] }
  const check = { missing: ['SQL'], lacking: [], excluded: [] }
  assert.deepEqual(checklist(check, filters), [
    { id: 'must', name: 'Must have', found: ['Python'], missing: ['SQL'] },
    { id: 'exclude', name: 'Exclude', found: [], missing: ['intern'] },
  ])
})
