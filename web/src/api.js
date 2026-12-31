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
  if (typeof body?.detail === 'string') throw new Error(body.detail)
  throw new Error(response.status >= 500 && !body ? OFFLINE : 'The request was not valid.')
}

export const getHealth = () => request('/api/health')

/** The text of a file that the browser cannot read itself. */
export async function readText(file, signal) {
  const form = new FormData()
  form.append('file', file)
  return (await request('/api/text', { method: 'POST', body: form, signal })).text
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

export function rankResumes({ jobDescription, method, files, signal }) {
  const form = new FormData()
  form.append('job_description', jobDescription)
  form.append('method', method)
  files.forEach((file) => form.append('files', file))
  return request('/api/rank', { method: 'POST', body: form, signal })
}
