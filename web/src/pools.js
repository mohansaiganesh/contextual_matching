import { request } from './api.js'

// Below the limits of the API for one request (MAX_BATCH_FILES and MAX_REQUEST_BYTES in api.py).
const BATCH_FILES = 100
const BATCH_BYTES = 50 * 1024 ** 2
export const PAGE = 50

const json = (body) => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const listPools = () => request('/api/pools')
export const getPool = (id) => request(`/api/pools/${id}`)
export const createPool = (name) => request('/api/pools', json({ name }))
export const deletePool = (id) => request(`/api/pools/${id}`, { method: 'DELETE' })
export const deleteResume = ({ poolId, id }) =>
  request(`/api/pools/${poolId}/resumes/${id}`, { method: 'DELETE' })

export function addToPool(id, files) {
  const form = new FormData()
  files.forEach((file) => form.append('files', file))
  return request(`/api/pools/${id}/resumes`, { method: 'POST', body: form })
}

const fileOf = (poolId, { id, name, size, problem }) => ({ poolId, id, name, size, problem })

/** One page of a pool in the order the resumes were added, as rows like those of `buildRows`. */
export async function listResumes(poolId, offset, failed = false) {
  const query = new URLSearchParams({ limit: PAGE, offset, failed })
  const resumes = await request(`/api/pools/${poolId}/resumes?${query}`)
  return resumes.map((resume) => ({
    file: fileOf(poolId, resume),
    result: null,
    position: null,
    skipped: null,
    check: null,
  }))
}

/** One page of a ranking. With `left`, of the resumes that do not fit the filters. */
export async function rankPool(
  poolId,
  { jobDescription, method, order, offset, filters, left, signal },
) {
  const body = {
    job_description: jobDescription,
    method,
    order,
    offset,
    limit: PAGE,
    filters,
    hidden: left,
  }
  const ranking = await request(`/api/pools/${poolId}/rank`, { ...json(body), signal })
  const rows = ranking.results.map((result) => ({
    file: fileOf(poolId, result),
    result,
    position: result.rank,
    skipped: null,
    check: result.check,
  }))
  return { ...ranking, rows }
}

/** Groups of files that each fit in one request. */
export function batches(files) {
  const groups = []
  let bytes = Infinity
  for (const file of files) {
    if (bytes + file.size > BATCH_BYTES || groups.at(-1).length === BATCH_FILES) {
      groups.push([])
      bytes = 0
    }
    groups.at(-1).push(file)
    bytes += file.size
  }
  return groups
}
