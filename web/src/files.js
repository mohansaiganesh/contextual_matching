// The same limits as the API (src/contextual_matching/api.py), checked before anything is uploaded.
export const MAX_FILES = 50
export const MAX_FILE_MB = 5
export const ACCEPTED = '.txt,.pdf,.docx'

export const isText = (file) => file.name.toLowerCase().endsWith('.txt')
export const isPdf = (file) => file.name.toLowerCase().endsWith('.pdf')

/** Why a file cannot be ranked, or null. */
export function fileProblem(file) {
  const name = file.name.toLowerCase()
  if (!ACCEPTED.split(',').some((suffix) => name.endsWith(suffix))) return 'not a TXT, PDF or DOCX file.'
  if (file.size > MAX_FILE_MB * 1024 ** 2) return `larger than ${MAX_FILE_MB} MB.`
  return null
}

export function formatSize(bytes) {
  if (bytes < 1024 ** 2) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  // Rounded up, so a file just over the limit does not read as "5.0 MB".
  return `${(Math.ceil((bytes / 1024 ** 2) * 10) / 10).toFixed(1)} MB`
}
