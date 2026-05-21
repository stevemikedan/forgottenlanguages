import { useState, useEffect, useCallback } from 'react'
import { useParams, Link } from 'react-router-dom'
import { getStones, getStone } from '../api/client'

const STATUS_COLORS = {
  candidate: 'bg-blue-900/50 text-blue-400 border-blue-700/50',
  confirmed: 'bg-green-900/50 text-green-400 border-green-700/50',
  rejected: 'bg-red-900/50 text-red-400 border-red-700/50',
  partial: 'bg-amber-900/50 text-amber-400 border-amber-700/50',
}

function StoneDetail({ stoneId, onClose }) {
  const [stone, setStone] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!stoneId) return
    setLoading(true)
    getStone(stoneId)
      .then((data) => setStone(data))
      .catch(() => setStone(null))
      .finally(() => setLoading(false))
  }, [stoneId])

  if (loading) {
    return (
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-6">
        <div className="skeleton h-6 w-48 mb-4" />
        <div className="skeleton h-4 w-full mb-2" />
        <div className="skeleton h-4 w-3/4 mb-2" />
        <div className="skeleton h-4 w-1/2" />
      </div>
    )
  }

  if (!stone) {
    return (
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-6 text-center text-gray-500">
        Stone not found.
      </div>
    )
  }

  return (
    <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-gray-700/50 flex items-start justify-between">
        <div>
          <h2 className="text-lg font-semibold text-gray-100">{stone.title}</h2>
          <div className="flex items-center gap-3 mt-1 text-sm text-gray-400">
            {stone.authors && <span>{stone.authors}</span>}
            {stone.year && <span>({stone.year})</span>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`text-xs px-2 py-0.5 rounded border ${
              STATUS_COLORS[stone.status] || STATUS_COLORS.candidate
            }`}
          >
            {stone.status || 'candidate'}
          </span>
          {onClose && (
            <button
              onClick={onClose}
              className="w-7 h-7 flex items-center justify-center rounded hover:bg-gray-700 text-gray-500 hover:text-gray-300 transition-colors"
            >
              x
            </button>
          )}
        </div>
      </div>

      {/* Details */}
      <div className="p-4 space-y-4">
        {stone.source_type && (
          <div>
            <span className="text-xs text-gray-500 uppercase tracking-wider">Source Type</span>
            <div className="text-sm text-gray-300 mt-0.5">{stone.source_type}</div>
          </div>
        )}

        {stone.abstract && (
          <div>
            <span className="text-xs text-gray-500 uppercase tracking-wider">Abstract</span>
            <div className="text-sm text-gray-300 mt-1 leading-relaxed">{stone.abstract}</div>
          </div>
        )}

        {stone.content && (
          <div>
            <span className="text-xs text-gray-500 uppercase tracking-wider">Content</span>
            <div className="text-sm text-gray-300 mt-1 leading-relaxed whitespace-pre-wrap max-h-60 overflow-y-auto">
              {stone.content}
            </div>
          </div>
        )}

        {stone.key_terms && stone.key_terms.length > 0 && (
          <div>
            <span className="text-xs text-gray-500 uppercase tracking-wider">Key Terms</span>
            <div className="flex flex-wrap gap-1 mt-1">
              {stone.key_terms.map((term, i) => (
                <span
                  key={i}
                  className="text-xs bg-gray-700/50 text-gray-400 px-2 py-0.5 rounded-full border border-gray-600/50"
                >
                  {term}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Matched posts */}
        {stone.matched_posts && stone.matched_posts.length > 0 && (
          <div>
            <span className="text-xs text-gray-500 uppercase tracking-wider">Matched Posts</span>
            <div className="mt-1 space-y-1">
              {stone.matched_posts.map((p, i) => (
                <Link
                  key={p.post_id || i}
                  to={`/posts/${p.post_id}`}
                  className="block text-sm text-emerald-400 hover:text-emerald-300 transition-colors"
                >
                  {p.title || `Post #${p.post_id}`}
                  {p.match_score != null && (
                    <span className="text-gray-500 ml-2">
                      ({Math.round(p.match_score * 100)}% match)
                    </span>
                  )}
                </Link>
              ))}
            </div>
          </div>
        )}

        {stone.url && (
          <div>
            <a
              href={stone.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-emerald-400 hover:text-emerald-300 transition-colors"
            >
              View source document
            </a>
          </div>
        )}
      </div>
    </div>
  )
}

export default function StonesBrowser() {
  const { id: selectedId } = useParams()
  const [stones, setStones] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')
  const [detailId, setDetailId] = useState(selectedId || null)
  const [page, setPage] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const pageSize = 20

  const fetchStones = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)
      const params = {
        skip: (page - 1) * pageSize,
        limit: pageSize,
      }
      if (statusFilter) params.status = statusFilter
      if (search) params.search = search

      const data = await getStones(params)
      setStones(data.items || (Array.isArray(data) ? data : []))
      setTotalCount(data.total || (Array.isArray(data) ? data.length : 0))
    } catch (err) {
      setError(err.userMessage || 'Failed to load stones.')
    } finally {
      setLoading(false)
    }
  }, [page, statusFilter, search])

  useEffect(() => {
    fetchStones()
  }, [fetchStones])

  useEffect(() => {
    if (selectedId) setDetailId(selectedId)
  }, [selectedId])

  const totalPages = Math.ceil(totalCount / pageSize)

  return (
    <div className="max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Rosetta Stones</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            Academic papers and reference materials for decoding
          </p>
        </div>
        <span className="text-sm text-gray-500">{totalCount} stones</span>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-4 mb-6 items-center">
        <input
          type="text"
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1) }}
          placeholder="Search stones..."
          className="flex-1 min-w-[200px] bg-gray-800/50 border border-gray-700/50 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
        />
        <select
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1) }}
          className="bg-gray-800/50 border border-gray-700/50 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
        >
          <option value="">All statuses</option>
          <option value="candidate">Candidate</option>
          <option value="confirmed">Confirmed</option>
          <option value="rejected">Rejected</option>
          <option value="partial">Partial</option>
        </select>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-900/20 border border-red-700/50 rounded-lg p-4 mb-4 text-red-400 text-sm">
          {error}
        </div>
      )}

      <div className="flex gap-6">
        {/* Table */}
        <div className="flex-1">
          <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
            {/* Header */}
            <div className="grid grid-cols-[1fr_120px_60px_80px_60px] gap-3 px-4 py-3 border-b border-gray-700/50 text-xs text-gray-500 uppercase tracking-wider">
              <div>Title</div>
              <div>Authors</div>
              <div>Year</div>
              <div>Status</div>
              <div>Matches</div>
            </div>

            {loading ? (
              <div className="divide-y divide-gray-700/50">
                {[...Array(8)].map((_, i) => (
                  <div key={i} className="grid grid-cols-[1fr_120px_60px_80px_60px] gap-3 px-4 py-3">
                    <div className="skeleton h-4 w-3/4" />
                    <div className="skeleton h-4 w-20" />
                    <div className="skeleton h-4 w-10" />
                    <div className="skeleton h-4 w-16" />
                    <div className="skeleton h-4 w-8" />
                  </div>
                ))}
              </div>
            ) : stones.length === 0 ? (
              <div className="p-12 text-center text-gray-500">
                No stones found.
              </div>
            ) : (
              <div className="divide-y divide-gray-700/50">
                {stones.map((stone) => (
                  <div
                    key={stone.id}
                    className={`grid grid-cols-[1fr_120px_60px_80px_60px] gap-3 px-4 py-3 hover:bg-gray-800/50 cursor-pointer transition-colors items-center ${
                      detailId === stone.id ? 'bg-gray-800/80 border-l-2 border-l-emerald-500' : ''
                    }`}
                    onClick={() => setDetailId(detailId === stone.id ? null : stone.id)}
                  >
                    <div className="text-sm text-gray-200 truncate font-medium">
                      {stone.title || 'Untitled'}
                    </div>
                    <div className="text-xs text-gray-500 truncate">
                      {stone.authors || '-'}
                    </div>
                    <div className="text-xs text-gray-500 font-mono">
                      {stone.year || '-'}
                    </div>
                    <div>
                      <span
                        className={`text-xs px-2 py-0.5 rounded border ${
                          STATUS_COLORS[stone.status] || STATUS_COLORS.candidate
                        }`}
                      >
                        {stone.status || 'candidate'}
                      </span>
                    </div>
                    <div className="text-xs text-gray-500 font-mono text-center">
                      {stone.match_count || stone.matched_posts?.length || 0}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-4">
              <div className="text-sm text-gray-500">Page {page} of {totalPages}</div>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page <= 1}
                  className="px-3 py-1.5 text-sm rounded-lg bg-gray-800 border border-gray-700 text-gray-400 hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page >= totalPages}
                  className="px-3 py-1.5 text-sm rounded-lg bg-gray-800 border border-gray-700 text-gray-400 hover:bg-gray-700 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Detail panel */}
        {detailId && (
          <div className="w-96 shrink-0">
            <StoneDetail
              stoneId={detailId}
              onClose={() => setDetailId(null)}
            />
          </div>
        )}
      </div>
    </div>
  )
}
