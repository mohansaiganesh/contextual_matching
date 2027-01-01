import { useEffect, useRef, useState } from 'react'
import { fileProblem } from './files.js'
import {
  addToPool,
  batches,
  createPool,
  deletePool,
  deleteResume,
  getPool,
  listPools,
  listResumes,
  PAGE,
  rankPool,
} from './pools.js'

const POLL_MS = 1000
const EMPTY = { rows: [], ranking: null }

// The open pool is in the address, so reloading the page keeps it open.
const idInAddress = () => new URLSearchParams(window.location.hash.slice(1)).get('pool')
const setAddress = (id) =>
  window.history.replaceState(null, '', id ? `#pool=${id}` : window.location.pathname)

/**
 * The saved pools and the one that is open. `view` holds the rows on screen: the start of the pool,
 * or a ranking of it. `show` applies a new view, so that the page can animate the change.
 */
export function usePool({ show }) {
  const [pools, setPools] = useState([])
  const [pool, setPool] = useState(null)
  const [view, setView] = useState(EMPTY)
  const [order, setOrder] = useState('score')
  const [upload, setUpload] = useState(null)
  const [ranking, setRanking] = useState(false)
  const [error, setError] = useState(null)
  // Changes when another pool is opened, so that late answers for the old one are ignored.
  const visit = useRef(0)
  const pending = useRef(null)
  const ranked = view.ranking !== null

  const fail = (problem) => setError(problem.message)

  const refreshPools = () =>
    listPools()
      .then(setPools)
      .catch(() => setPools([]))

  const close = () => {
    visit.current += 1
    pending.current?.abort()
    setPool(null)
    setView(EMPTY)
    setUpload(null)
    setRanking(false)
    setOrder('score')
    setError(null)
    setAddress(null)
    refreshPools()
  }

  const open = async (id) => {
    const current = ++visit.current
    setError(null)
    try {
      const [opened, rows] = await Promise.all([getPool(id), listResumes(id, 0)])
      if (visit.current !== current) return false
      setPool(opened)
      setView({ rows, ranking: null })
      setOrder('score')
      setAddress(id)
      return true
    } catch (problem) {
      if (visit.current === current) {
        close()
        fail(problem)
      }
      return false
    }
  }

  useEffect(() => {
    refreshPools()
    const id = idInAddress()
    if (id) open(id)
  }, [])

  const working = pool !== null && (pool.waiting > 0 || upload?.active)
  useEffect(() => {
    if (!working) return undefined
    const timer = setInterval(() => {
      const current = visit.current
      getPool(pool.id)
        .then((latest) => visit.current === current && setPool(latest))
        .catch(() => {}) // the next one may work
    }, POLL_MS)
    return () => clearInterval(timer)
  }, [working, pool?.id])

  const send = async (id, files) => {
    const current = visit.current
    const usable = files.filter((file) => fileProblem(file) === null)
    const progress = {
      active: true,
      sent: 0,
      total: usable.length,
      duplicates: 0,
      skipped: files.length - usable.length,
      rest: [],
    }
    setError(null)
    setUpload({ ...progress })
    const groups = batches(usable)
    for (const [index, group] of groups.entries()) {
      try {
        const answer = await addToPool(id, group)
        if (visit.current !== current) return
        progress.sent += group.length
        progress.duplicates += answer.duplicates
        progress.skipped += answer.skipped.length
        setPool(answer.pool)
        setUpload({ ...progress })
      } catch (problem) {
        if (visit.current !== current) return
        setUpload({ ...progress, active: false, rest: groups.slice(index).flat() })
        fail(problem)
        return
      }
    }
    setUpload({ ...progress, active: false })
    const rows = await listResumes(id, 0).catch(() => [])
    if (visit.current === current) setView((now) => (now.ranking ? now : { rows, ranking: null }))
  }

  const create = async (name, files = []) => {
    try {
      const { id } = await createPool(name)
      if (await open(id)) {
        if (files.length > 0) send(id, files)
        return true
      }
    } catch (problem) {
      fail(problem)
    }
    return false
  }

  /**
   * Rank the pool, or get the next page or another order of the same ranking. `wanted` says what to
   * rank by: `query`, whether that is `byKeywords`, `method` and `filters`. With `left`, the list
   * has the resumes that do not fit the filters.
   */
  const rank = async (wanted, { nextOrder = 'score', more = false, left = false } = {}) => {
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setError(null)
    setRanking(true)
    try {
      const offset = more ? view.rows.length : 0
      const { signal } = controller
      const result = await rankPool(pool.id, {
        jobDescription: wanted.query,
        method: wanted.method,
        filters: wanted.filters,
        left,
        order: nextOrder,
        offset,
        signal,
      })
      if (signal.aborted) return
      const { rows, ...answer } = result
      const latest = { ...answer, ...wanted, method: answer.method, left }
      // Resumes that were added meanwhile can move one onto the next page as well.
      const known = new Set(more ? view.rows.map((row) => row.file.id) : [])
      const added = rows.filter((row) => !known.has(row.file.id))
      const change = () => {
        setView({ rows: more ? [...view.rows, ...added] : rows, ranking: latest })
        setOrder(nextOrder)
      }
      if (more) change()
      else show(change)
    } catch (problem) {
      if (!controller.signal.aborted) fail(problem)
    } finally {
      if (pending.current === controller) setRanking(false)
    }
  }

  const showMore = async () => {
    try {
      const rows = await listResumes(pool.id, view.rows.length)
      setView((now) => ({ ...now, rows: [...now.rows, ...rows] }))
    } catch (problem) {
      fail(problem)
    }
  }

  /** The job description changed, so the ranking no longer belongs to it. */
  const clearRanking = () => {
    if (pool === null || (!ranked && !ranking)) return
    pending.current?.abort()
    setRanking(false)
    setView((now) => ({
      rows: now.rows.map((row) => ({ ...row, result: null, position: null })),
      ranking: null,
    }))
    const current = visit.current
    listResumes(pool.id, 0)
      .then((rows) => {
        if (visit.current === current)
          setView((now) => (now.ranking ? now : { rows, ranking: null }))
      })
      .catch(() => {})
  }

  const remove = async () => {
    try {
      await deletePool(pool.id)
      close()
      return true
    } catch (problem) {
      fail(problem)
      return false
    }
  }

  const removeResume = async (file) => {
    await deleteResume(file)
    setPool(await getPool(pool.id))
    setView((now) => ({
      rows: now.rows.filter((row) => row.file.id !== file.id),
      ranking: now.ranking && { ...now.ranking, total: now.ranking.total - 1 },
    }))
  }

  return {
    pools,
    pool,
    view,
    order,
    upload,
    ranking,
    error,
    hasMore:
      view.rows.length >= PAGE && view.rows.length < (view.ranking?.total ?? pool?.total ?? 0),
    open,
    close,
    create,
    add: (files) => send(pool.id, files),
    rank,
    showMore,
    clearRanking,
    remove,
    removeResume,
  }
}
