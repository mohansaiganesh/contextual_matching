// The same limits as the API (src/contextual_matching/api.py), checked before anything is uploaded.
export const MAX_FILES = 50
export const MAX_FILE_MB = 5
export const ACCEPTED = '.txt,.pdf,.docx'

export const isText = (file) => file.name.toLowerCase().endsWith('.txt')
export const isPdf = (file) => file.name.toLowerCase().endsWith('.pdf')

/** Resumes of a saved pool are on the server and have an ID. Their names can repeat. */
export const isStored = (file) => file.poolId !== undefined
export const keyOf = (file) => (isStored(file) ? file.id : file.name)

/** Why a file cannot be ranked, or null. */
export function fileProblem(file) {
  if (isStored(file)) return file.problem ?? null
  const name = file.name.toLowerCase()
  if (!ACCEPTED.split(',').some((suffix) => name.endsWith(suffix)))
    return 'not a TXT, PDF or DOCX file.'
  if (file.size > MAX_FILE_MB * 1024 ** 2) return `larger than ${MAX_FILE_MB} MB.`
  return null
}

/**
 * `current` with the `added` files. A ranking tells files apart by their name, so another file with
 * a name that is taken gets a number, like "resume (2).pdf". The same file again is left out.
 */
export function mergeFiles(current, added) {
  const byName = new Map(current.map((file) => [file.name, file]))
  const lastNumber = new Map()
  const isSame = (a, b) => a.size === b.size && a.lastModified === b.lastModified
  for (const file of added) {
    const dot = file.name.lastIndexOf('.')
    const [stem, suffix] =
      dot > 0 ? [file.name.slice(0, dot), file.name.slice(dot)] : [file.name, '']
    let name = file.name
    let number = lastNumber.get(file.name) ?? 1
    while (byName.has(name) && !isSame(byName.get(name), file)) {
      number += 1
      name = `${stem} (${number})${suffix}`
    }
    lastNumber.set(file.name, number)
    if (byName.has(name)) continue
    const { type, lastModified } = file
    byName.set(name, name === file.name ? file : new File([file], name, { type, lastModified }))
  }
  return [...byName.values()]
}

export function formatSize(bytes) {
  if (bytes < 1024 ** 2) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  // Rounded up, so a file just over the limit does not read as "5.0 MB".
  return `${(Math.ceil((bytes / 1024 ** 2) * 10) / 10).toFixed(1)} MB`
}
