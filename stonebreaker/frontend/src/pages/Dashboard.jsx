import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { getVariants, getDictionary } from '../api/client'
import ProgressBar from '../components/ProgressBar'
import ConfidenceBadge from '../components/ConfidenceBadge'
import SignalTag from '../components/SignalTag'

function StatCard({ label, value, sub }) {
  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700/50 p-5">
      <div className="text-xs text-gray-500 uppercase tracking-wider font-medium">{label}</div>
      <div className="mt-1 text-2xl font-bold text-gray-100 font-mono">{value}</div>
      {sub && <div className="mt-1 text-xs text-gray-500">{sub}</div>}
    </div>
  )
}

function SkeletonCard() {
  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700/50 p-5">
      <div className="skeleton h-3 w-20 mb-2" />
      <div className="skeleton h-8 w-16 mb-2" />
      <div className="skeleton h-3 w-28" />
    </div>
  )
}

function SkeletonVariantCard() {
  return (
    <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4">
      <div className="skeleton h-5 w-32 mb-3" />
      <div className="skeleton h-3 w-24 mb-2" />
      <div className="skeleton h-3 w-20 mb-3" />
      <div className="skeleton h-2 w-full" />
    </div>
  )
}

export default function Dashboard() {
  const [variants, setVariants] = useState([])
  const [recentEntries, setRecentEntries] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false

    async function fetchData() {
      try {
        setLoading(true)
        setError(null)

        const [variantsData, dictData] = await Promise.all([
          getVariants().catch(() => []),
          getDictionary({ limit: 10, sort_by: 'created_at', sort_dir: 'desc' }).catch(() => ({ items: [] })),
        ])

        if (cancelled) return
        setVariants(Array.isArray(variantsData) ? variantsData : [])
        setRecentEntries(dictData?.items || (Array.isArray(dictData) ? dictData : []))
      } catch (err) {
        if (!cancelled) {
          setError(err.userMessage || 'Failed to load dashboard data.')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    fetchData()
    return () => { cancelled = true }
  }, [])

  const totalPosts = variants.reduce((sum, v) => sum + (v.post_count || 0), 0)
  const totalDictEntries = variants.reduce((sum, v) => sum + (v.dictionary_size || 0), 0)
  const avgProgress = variants.length > 0
    ? variants.reduce((sum, v) => sum + (v.decode_progress || 0), 0) / variants.length
    : 0

  if (error) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="text-center py-20">
          <div className="text-red-400 text-lg mb-2">Connection Error</div>
          <div className="text-gray-500 mb-4">{error}</div>
          <button
            onClick={() => window.location.reload()}
            className="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg hover:bg-gray-700 transition-colors border border-gray-700"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-100 tracking-tight">STONEBREAKER</h1>
        <p className="text-gray-500 mt-1">Forgotten Languages Decoder</p>
      </div>

      {/* Stats Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {loading ? (
          <>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </>
        ) : (
          <>
            <StatCard label="Total Posts" value={totalPosts} sub="across all variants" />
            <StatCard label="Variants" value={variants.length} sub="language variants tracked" />
            <StatCard label="Dictionary" value={totalDictEntries} sub="mapped tokens" />
            <StatCard
              label="Avg Progress"
              value={`${Math.round(avgProgress * 100)}%`}
              sub="average decode rate"
            />
          </>
        )}
      </div>

      {/* Variant Progress Grid */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-200">Variant Progress</h2>
          <Link
            to="/variants"
            className="text-sm text-emerald-400 hover:text-emerald-300 transition-colors"
          >
            View all
          </Link>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <SkeletonVariantCard />
            <SkeletonVariantCard />
            <SkeletonVariantCard />
          </div>
        ) : variants.length === 0 ? (
          <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-8 text-center">
            <div className="text-gray-500 mb-2">No variants found</div>
            <div className="text-gray-600 text-sm">Ingest some posts to get started.</div>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {variants.map((v) => (
              <Link
                key={v.name || v.variant_name}
                to={`/variants/${encodeURIComponent(v.name || v.variant_name)}`}
                className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4 hover:bg-gray-800 hover:border-gray-600 transition-all group"
              >
                <div className="flex items-start justify-between mb-2">
                  <div>
                    <div className="font-semibold text-gray-200 group-hover:text-emerald-400 transition-colors">
                      {v.name || v.variant_name}
                    </div>
                    {v.fl_label && (
                      <div className="text-xs text-gray-500 mt-0.5">{v.fl_label}</div>
                    )}
                  </div>
                  <ConfidenceBadge confidence={v.avg_confidence || v.decode_progress || 0} />
                </div>
                <div className="flex gap-4 text-xs text-gray-500 mb-3">
                  <span>{v.post_count || 0} posts</span>
                  <span>{v.dictionary_size || 0} entries</span>
                </div>
                <ProgressBar value={v.decode_progress || 0} height="h-1.5" />
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Recent Dictionary Additions */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-200">Recent Dictionary Entries</h2>
          <Link
            to="/dictionary"
            className="text-sm text-emerald-400 hover:text-emerald-300 transition-colors"
          >
            Browse all
          </Link>
        </div>

        {loading ? (
          <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 divide-y divide-gray-700/50">
            {[...Array(5)].map((_, i) => (
              <div key={i} className="p-3 flex items-center gap-4">
                <div className="skeleton h-4 w-24" />
                <div className="skeleton h-4 w-16" />
                <div className="skeleton h-4 w-20" />
              </div>
            ))}
          </div>
        ) : recentEntries.length === 0 ? (
          <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-8 text-center">
            <div className="text-gray-500">No dictionary entries yet</div>
          </div>
        ) : (
          <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 divide-y divide-gray-700/50 overflow-hidden">
            {recentEntries.map((entry, i) => (
              <div key={entry.id || i} className="p-3 flex items-center gap-4 hover:bg-gray-800/50 transition-colors">
                <span className="font-mono text-sm text-emerald-400 w-32 truncate">
                  {entry.conlang}
                </span>
                <span className="text-gray-400 text-sm">-&gt;</span>
                <span className="text-sm text-gray-200 flex-1 truncate">
                  {entry.english}
                </span>
                <span className="text-xs text-gray-500 w-20 truncate">
                  {entry.variant}
                </span>
                <ConfidenceBadge confidence={entry.confidence || 0} />
                <SignalTag signal={entry.signal_type} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
