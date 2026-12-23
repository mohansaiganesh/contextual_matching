import jobDescription from '../../examples/job_description.txt?raw'

const resumes = import.meta.glob('../../examples/resumes/*.txt', {
  query: '?raw',
  import: 'default',
  eager: true,
})

export const sampleJobDescription = jobDescription.trim()

export const createSampleFiles = () =>
  Object.entries(resumes).map(
    ([path, text]) => new File([text], path.split('/').pop(), { type: 'text/plain' }),
  )
