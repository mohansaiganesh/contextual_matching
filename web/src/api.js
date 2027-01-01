import { isStored } from './files.js'

const OFFLINE = 'The server is not responding. Start it with "cmatch serve" and try again.'

export async function request(path, options) {
  let response
  try {
    response = await fetch(path, options)
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error(OFFLINE)
  }
  if (response.status === 204) return null
  const body = await response.json().catch(() => null)
  if (response.ok && body) return body
  // Validation errors from FastAPI hold a list instead of a message.
  if (typeof body?.detail === 'string')
    throw Object.assign(new Error(body.detail), { status: response.status })
  throw new Error(response.status >= 500 && !body ? OFFLINE : 'The request was not valid.')
}

export const getHealth = () => request('/api/health')

/** The text of a file that the browser cannot read itself. */
export async function readText(file, signal) {
  const form = new FormData()
  form.append('file', file)
  return (await request('/api/text', { method: 'POST', body: form, signal })).text
}

const BUSY_WAIT_MS = 2000
const BUSY_TRIES = 5

/**
 * A ranked resume as `{ job, passages, standard }`. `job` is the job description in passages. Those
 * that the model `compared` have the position in `passages` of the closest one as `nearest`, and its
 * `similarity`. The passages of the resume have an `effect` from 0 to 1, by how much they raise the
 * meaning score, and the position in `job` of the closest one as `match`, or null. `standard` holds
 * the limits for showing these, see marks.js. The server explains few resumes at a time, so this
 * waits for its turn.
 */
export async function explainResume(file, jobDescription, signal) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await request(...explainRequest(file, jobDescription, signal))
    } catch (error) {
      if (error.status !== 503 || attempt === BUSY_TRIES) throw error
      await new Promise((resolve) => setTimeout(resolve, BUSY_WAIT_MS))
      signal.throwIfAborted()
    }
  }
}

function explainRequest(file, jobDescription, signal) {
  if (isStored(file)) {
    const body = JSON.stringify({ job_description: jobDescription })
    const headers = { 'Content-Type': 'application/json' }
    const path = `/api/pools/${file.poolId}/resumes/${file.id}/explain`
    return [path, { method: 'POST', headers, body, signal }]
  }
  const form = new FormData()
  form.append('job_description', jobDescription)
  form.append('file', file)
  return ['/api/explain', { method: 'POST', body: form, signal }]
}

/** The first lines of a resume in a saved pool, or its full text. */
export const readStoredText = async ({ poolId, id }, signal) =>
  (await request(`/api/pools/${poolId}/resumes/${id}/text`, { signal })).text

/** The original file of a resume in a saved pool. */
export async function readStoredFile({ poolId, id }, signal) {
  const response = await fetch(`/api/pools/${poolId}/resumes/${id}/file`, { signal })
  if (!response.ok) throw new Error('The file could not be loaded. Close it and try again.')
  return response.blob()
}

/** Which files have the keywords: `checks` by the name of the file, and other names in `also`. */
export function checkResumes({ filters, files, signal }) {
  const form = new FormData()
  form.append('filters', JSON.stringify(filters))
  files.forEach((file) => form.append('files', file))
  return request('/api/check', { method: 'POST', body: form, signal })
}

export function rankResumes({ jobDescription, method, files, signal }) {
  const form = new FormData()
  form.append('job_description', jobDescription)
  form.append('method', method)
  files.forEach((file) => form.append('files', file))
  return request('/api/rank', { method: 'POST', body: form, signal })
}
