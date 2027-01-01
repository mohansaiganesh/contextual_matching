import { keyOf } from './files.js'

// Each order sorts by one field of a result from the API.
export const ORDERS = [
  { id: 'score', name: 'Combined' },
  { id: 'keyword_score', name: 'Keywords' },
  { id: 'semantic_score', name: 'Meaning' },
]

// Browsers escape quotes in uploaded file names, and the API returns the escaped name.
const uploadedName = (file) => file.name.replaceAll('"', '%22')

const skipReason = (file, skipped) => {
  const prefix = `${uploadedName(file)}: `
  return skipped.find((message) => message.startsWith(prefix))?.slice(prefix.length) ?? null
}

/**
 * One row per file. Ranked files come first, best to worst; ties keep the order of `files`.
 * `checks` says by the name of a file how it compares with the filters.
 */
export function buildRows(files, ranking, order, checks) {
  if (!ranking)
    return files.map((file) => ({
      file,
      result: null,
      position: null,
      skipped: null,
      check: null,
    }))

  const byName = new Map(ranking.results.map((result) => [result.name, result]))
  const rows = files.map((file) => ({
    file,
    result: byName.get(uploadedName(file)) ?? null,
    skipped: skipReason(file, ranking.skipped),
    check: checks?.[uploadedName(file)] ?? null,
  }))
  const ranked = rows
    .filter((row) => row.result)
    .sort((a, b) => b.result[order] - a.result[order])
    .map((row, index) => ({ ...row, position: index + 1 }))
  return [
    ...ranked,
    ...rows.filter((row) => !row.result).map((row) => ({ ...row, position: null })),
  ]
}

/**
 * What a resume that is opened needs to explain its place, or null if it has none. `query` is what
 * it was ranked by, which is the keywords of the filters if `byKeywords` is true.
 */
export function reasonFor(file, rows, { query, byKeywords, filters }) {
  const row = rows.find((one) => keyOf(one.file) === keyOf(file))
  if (!row?.result) return null
  return { result: row.result, check: row.check, jobDescription: query, byKeywords, filters }
}

/** Messages that do not belong to a single row. */
export const generalNotices = (files, { notices, skipped }) => [
  ...notices,
  ...skipped.filter(
    (message) => !files.some((file) => message.startsWith(`${uploadedName(file)}: `)),
  ),
]
