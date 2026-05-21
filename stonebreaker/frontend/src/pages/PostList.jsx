import { useState, useEffect, useCallback } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { getPosts, getVariants } from '../api/client'
import ProgressBar from '../components/ProgressBar'

export default function PostList() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()

  const [posts, setPosts] = useState([])
  const [variants, setVariants] = useState([])
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [search, setSearch] = useState(searchParams.get('q') || '')
  const [variantFilter, setVariantFilter] = useState(searchParams.get('variant') || '')
  const [page, setPage] = useState(parseInt(searchParams.get('page') || '1', 10))
  const pageSize = 20

  const fetchPosts = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const params = {
        skip: (page - 1) * pageSize,
        limit: pageSize,
      }
      if (search) params.search = search
      if (variantFilter) params.variant = variantFilter

      const data = await getPosts(params)
      setPosts(data.items || (Array.isArray(data) ? data : []))
      setTotalCount(data.total || (Array.isArray(data) ? data.length : 0))
    } catch (err) {
      setError(err.userMessage || 'Failed to load posts.')
    } finally {
      setLoading(false)
    }
  }, [page, search, variantFilter])

  useEffect(() => {
    getVariants().then((data) => {
      setVariants(Array.isArray(data) ? data : [])
    }).catch(() => {})
  }, [])

  useEffect(() => {
    fetchPosts()
  }, [fetchPosts])

  useEffect(() => {
    const params = {}
    if (search) params.q = search
    if (variantFilter) params.variant = variantFilter
    if (page > 1) params.page = page.toString()
    setSearchParams(params, { replace: true })
  }, [search, variantFilter, page, setSearchParams])

  const totalPages = Math.ceil(totalCount / pageSize)

  const handleSearch = (e) => {
    e.preventDefault()
    setPage(1)
    fetchPosts()
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-100">Posts</h1>
        <span className="text-sm text-gray-500">{totalCount} total</span>
      </div>

      {/* Filters */}
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4 mb-6">
        <form onSubmit={handleSearch} className="flex flex-wrap gap-4 items-end">
          <div className="flex-1 min-w-[200px]">
            <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1">Search</label>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search post titles..."
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
            />
          </div>

          <div className="w-48">
            <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1">Variant</label>
            <select
              value={variantFilter}
              onChange={(e) => { setVariantFilter(e.target.value); setPage(1) }}
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
            >
              <option value="">All variants</option>
              {variants.map((v) => (
                <option key={v.name || v.variant_name} value={v.name || v.variant_name}>
                  {v.name || v.variant_name}
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-sm rounded-lg transition-colors"
          >
            Search
          </button>

          {(search || variantFilter) && (
            <button
              type="button"
              onClick={() => { setSearch(''); setVariantFilter(''); setPage(1) }}
              className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-gray-300 text-sm rounded-lg transition-colors"
            >
              Clear
            </button>
          )}
        </form>
      </div>

      {/* Error State */}
      {error && (
        <div className="bg-red-900/20 border border-red-700/50 rounded-lg p-4 mb-6 text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Results */}
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
        {/* Table header */}
        <div className="grid grid-cols-[1fr_120px_180px_80px_100px] gap-4 px-4 py-3 border-b border-gray-700/50 text-xs text-gray-500 uppercase tracking-wider">
          <div>Title</div>
          <div>Date</div>
          <div>Variants</div>
          <div>Script</div>
          <div>Progress</div>
        </div>

        {loading ? (
          <div className="divide-y divide-gray-700/50">
            {[...Array(8)].map((_, i) => (
              <div key={i} className="grid grid-cols-[1fr_120px_180px_80px_100px] gap-4 px-4 py-3">
                <div className="skeleton h-4 w-3/4" />
                <div className="skeleton h-4 w-20" />
                <div className="skeleton h-4 w-24" />
                <div className="skeleton h-4 w-12" />
                <div className="skeleton h-4 w-16" />
              </div>
            ))}
          </div>
        ) : posts.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            {search || variantFilter ? 'No posts match your filters.' : 'No posts ingested yet.'}
          </div>
        ) : (
          <div className="divide-y divide-gray-700/50">
            {posts.map((post) => {
              const isNonLadd = post.detected_variant && post.detected_variant !== 'ladd'
              return (
                <div
                  key={post.id}
                  className={`grid grid-cols-[1fr_120px_180px_80px_100px] gap-4 px-4 py-3 hover:bg-gray-800/50 cursor-pointer transition-colors items-center ${isNonLadd ? 'opacity-50' : ''}`}
                  onClick={() => navigate(`/posts/${post.id}`)}
                >
                  <div className="text-sm text-gray-200 truncate font-medium flex items-center gap-2">
                    <span className="truncate">{post.title || 'Untitled'}</span>
                    {post.has_citations === 1 && (
                      <span
                        className="flex-shrink-0 text-xs bg-blue-900/40 text-blue-400 px-1.5 py-0.5 rounded border border-blue-700/50"
                        title="Has citations/bibliography"
                      >
                        cite
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-gray-500 font-mono">
                    {post.published_date
                      ? new Date(post.published_date).toLocaleDateString()
                      : post.date
                        ? new Date(post.date).toLocaleDateString()
                        : '-'}
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {(post.variants || []).map((v) => (
                      <span
                        key={v}
                        className="text-xs bg-gray-700/50 text-gray-400 px-2 py-0.5 rounded-full border border-gray-600/50"
                      >
                        {v}
                      </span>
                    ))}
                    {(!post.variants || post.variants.length === 0) && post.variant && (
                      <span className="text-xs bg-gray-700/50 text-gray-400 px-2 py-0.5 rounded-full border border-gray-600/50">
                        {post.variant}
                      </span>
                    )}
                  </div>
                  <div>
                    {post.detected_variant && (
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full border ${
                          post.detected_variant === 'ladd'
                            ? 'bg-emerald-900/30 text-emerald-400 border-emerald-700/50'
                            : post.detected_variant === 'unknown'
                              ? 'bg-amber-900/30 text-amber-400 border-amber-700/50'
                              : 'bg-purple-900/30 text-purple-400 border-purple-700/50'
                        }`}
                      >
                        {post.detected_variant}
                      </span>
                    )}
                  </div>
                  <div className="w-full">
                    <ProgressBar value={post.decode_progress || 0} height="h-1.5" />
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between mt-4">
          <div className="text-sm text-gray-500">
            Page {page} of {totalPages}
          </div>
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
  )
}
