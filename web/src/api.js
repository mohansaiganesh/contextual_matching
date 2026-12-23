const OFFLINE = 'The server is not responding. Start it with "cmatch serve" and try again.'

async function request(path, options) {
  let response
  try {
    response = await fetch(path, options)
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error(OFFLINE)
  }
  const body = await response.json().catch(() => null)
  if (response.ok && body) return body
  // Validation errors from FastAPI hold a list instead of a message.
  if (typeof body?.detail === 'string') throw new Error(body.detail)
  throw new Error(response.status >= 500 ? OFFLINE : 'The request was not valid.')
}

export const getHealth = () => request('/api/health')

/** The text of a file that the browser cannot read itself. */
export async function readText(file, signal) {
  const form = new FormData()
  form.append('file', file)
  return (await request('/api/text', { method: 'POST', body: form, signal })).text
}

export function rankResumes({ jobDescription, method, files, signal }) {
  const form = new FormData()
  form.append('job_description', jobDescription)
  form.append('method', method)
  files.forEach((file) => form.append('files', file))
  return request('/api/rank', { method: 'POST', body: form, signal })
}
