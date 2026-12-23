import { MAX_FILES } from './files.js'

// references/ is not in git. These globs are empty without it, where an import would fail the build.
const descriptions = import.meta.glob('../../references/job_description.txt', {
  query: '?raw',
  import: 'default',
  eager: true,
})
const first = import.meta.glob('../../references/resumes/*.txt', {
  query: '?raw',
  import: 'default',
  eager: true,
})
const more = import.meta.glob('../../references/resumes_50/*.txt', {
  query: '?raw',
  import: 'default',
  eager: true,
})
const resumes = [...Object.entries(first), ...Object.entries(more)]

/** No more than can be ranked at once, and 0 without references/. */
export const MAX_SAMPLES = Math.min(resumes.length, MAX_FILES)
export const SAMPLE_COUNTS = [5, 10, 25, 50].filter((count) => count <= MAX_SAMPLES)

export const sampleJobDescription = (Object.values(descriptions)[0] ?? '').trim()

export const createSampleFiles = (count) =>
  resumes
    .slice(0, count)
    .map(([path, text]) => new File([text], path.split('/').pop(), { type: 'text/plain' }))
