import { keyOf } from './files.js'

// Where the sheets stand. Distances are given as the size a sheet appears at: 1 is right in front.

// How much farther the zero line is than the front line, in viewing distances.
const DEPTH = 1.5
const WIDEST_STEP = 0.4
// Before a ranking all sheets stand here, so that no order is implied.
const WAITING_SIZE = 0.62

/** The size of a sheet with this score. BM25 can be negative on very small sets. */
const sizeAt = (score) => 1 / (1 + (1 - Math.min(1, Math.max(0, score))) * DEPTH)

export const RULE = [1, 0.75, 0.5, 0.25, 0].map((score) => ({ score, size: sizeAt(score) }))

/**
 * The place of every sheet by the key of its file. `across` runs from 0 (left) to 1 (right). The front sheet
 * is on the right, so the sheets behind it still show where their names begin.
 * Expects the rows of `buildRows` without the files that cannot be ranked.
 */
export function placeSheets(rows, order) {
  const step = rows.length > 1 ? Math.min(WIDEST_STEP, 1 / (rows.length - 1)) : 0
  const start = (1 - step * (rows.length - 1)) / 2
  return new Map(
    rows.map(({ file, result }, index) => {
      const across = start + index * step
      // Sheets at the same distance overlap, so each one stands a hair in front of its left neighbor.
      return [
        keyOf(file),
        result
          ? { across: 1 - across, size: sizeAt(result[order]) - index * 0.0002 }
          : { across, size: WAITING_SIZE + index * 0.0002 },
      ]
    }),
  )
}
