import { useState, useEffect, useMemo } from 'react'
import { Link } from 'react-router-dom'
import { getVariants } from '../api/client'
import ProgressBar from '../components/ProgressBar'
import ConfidenceBadge from '../components/ConfidenceBadge'

const SORT_OPTIONS = [
  { value: 'name', label: 'Name' },
  { value: 'post_count', label: 'Posts' },
  { value: 'dictionary_size', label: 'Dictionary' },
  { value: 'decode_progress', label: 'Progress' },
]

export default function VariantExplorer() {
  const [variants, setVariants] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [sortBy, setSortBy] = useState('name')
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    getVariants()
      .then((data) => {
        if (!cancelled) setVariants(Array.isArray(data) ? data : [])
      })
      .catch((err) => {
        if (!cancelled) setError(err.userMessage || 'Failed to load variants.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => { cancelled = true }
  }, [])

  const filtered = useMemo(() => {
    let list = [...variants]

    if (search) {
      const q = search.toLowerCase()
      list = list.filter(
        (v) =>
          (v.name || v.variant_name || '').toLowerCase().includes(q) ||
          (v.fl_label || '').toLowerCase().includes(q)
      )
    }

    list.sort((a, b) => {
      const aName = a.name || a.variant_name || ''
      const bName = b.name || b.variant_name || ''
      switch (sortBy) {
        case 'post_count':
          return (b.post_count || 0) - (a.post_count || 0)
        case 'dictionary_size':
          return (b.dictionary_size || 0) - (a.dictionary_size || 0)
        case 'decode_progress':
          return (b.decode_progress || 0) - (a.decode_progress || 0)
        default:
          return aName.localeCompare(bName)
      }
    })

    return list
  }, [variants, search, sortBy])

  if (error) {
    return (
      <div className="max-w-6xl mx-auto text-center py-20">
        <div className="text-red-400 text-lg mb-2">Error</div>
        <div className="text-gray-500 mb-4">{error}</div>
        <button
          onClick={() => window.location.reload()}
          className="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg hover:bg-gray-700 transition-colors border border-gray-700"
        >
          Retry
        </button>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-100">Language Variants</h1>
        <span className="text-sm text-gray-500">{variants.length} variants</span>
      </div>

      {/* Controls */}
      <div className="flex flex-wrap gap-4 mb-6">
        <div className="flex-1 min-w-[200px]">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search variants..."
            className="w-full bg-gray-800/50 border border-gray-700/50 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">Sort:</span>
          {SORT_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setSortBy(opt.value)}
              className={`text-xs px-3 py-1.5 rounded-lg border transition-colors ${
                sortBy === opt.value
                  ? 'border-emerald-600 bg-emerald-900/30 text-emerald-400'
                  : 'border-gray-700 text-gray-500 hover:text-gray-300 hover:border-gray-600'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Grid */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-5">
              <div className="skeleton h-6 w-32 mb-3" />
              <div className="skeleton h-3 w-24 mb-2" />
              <div className="skeleton h-3 w-20 mb-2" />
              <div className="skeleton h-3 w-28 mb-4" />
              <div className="skeleton h-2 w-full" />
            </div>
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-12 text-center">
          <div className="text-gray-500 text-lg mb-1">No Variants Found</div>
          <div className="text-gray-600 text-sm">
            {search ? 'Try a different search term.' : 'Ingest some posts to discover language variants.'}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((v) => {
            const name = v.name || v.variant_name
            return (
              <Link
                key={name}
                to={`/variants/${encodeURIComponent(name)}`}
                className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-5 hover:bg-gray-800 hover:border-gray-600 transition-all group"
              >
                <div className="flex items-start justify-between mb-3">
                  <div>
                    <h3 className="text-lg font-semibold text-gray-200 group-hover:text-emerald-400 transition-colors">
                      {name}
                    </h3>
                    {v.fl_label && (
                      <div className="text-xs text-gray-500 mt-0.5">{v.fl_label}</div>
                    )}
                  </div>
                  <ConfidenceBadge confidence={v.avg_confidence || v.decode_progress || 0} size="md" />
                </div>

                <div className="grid grid-cols-2 gap-2 mb-4 text-sm">
                  <div>
                    <div className="text-gray-500 text-xs">Posts</div>
                    <div className="text-gray-200 font-mono">{v.post_count || 0}</div>
                  </div>
                  <div>
                    <div className="text-gray-500 text-xs">Dictionary</div>
                    <div className="text-gray-200 font-mono">{v.dictionary_size || 0}</div>
                  </div>
                </div>

                <div>
                  <div className="text-xs text-gray-500 mb-1">Decode Progress</div>
                  <ProgressBar value={v.decode_progress || 0} height="h-1.5" />
                </div>
              </Link>
            )
          })}
        </div>
      )}
    </div>
  )
}
