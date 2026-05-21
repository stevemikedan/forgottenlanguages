import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  getVariant,
  getVariantPosts,
  getVariantDictionary,
  getUnmappedTokens,
} from '../api/client'
import ProgressBar from '../components/ProgressBar'
import ConfidenceBadge from '../components/ConfidenceBadge'
import SignalTag from '../components/SignalTag'

export default function VariantDetail() {
  const { name } = useParams()
  const [variant, setVariant] = useState(null)
  const [posts, setPosts] = useState([])
  const [dictionary, setDictionary] = useState([])
  const [unmapped, setUnmapped] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    Promise.all([
      getVariant(name).catch(() => null),
      getVariantPosts(name, { limit: 10 }).catch(() => []),
      getVariantDictionary(name).catch(() => []),
      getUnmappedTokens(name).catch(() => []),
    ])
      .then(([variantData, postsData, dictData, unmappedData]) => {
        if (cancelled) return
        setVariant(variantData)
        setPosts(postsData?.items || (Array.isArray(postsData) ? postsData : []))
        const dictItems = dictData?.items || (Array.isArray(dictData) ? dictData : [])
        setDictionary(dictItems)
        setUnmapped(Array.isArray(unmappedData) ? unmappedData : unmappedData?.tokens || [])
      })
      .catch((err) => {
        if (!cancelled) setError(err.userMessage || 'Failed to load variant.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => { cancelled = true }
  }, [name])

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="skeleton h-8 w-48 mb-4" />
        <div className="skeleton h-4 w-32 mb-6" />
        <div className="skeleton h-2 w-64 mb-8" />
        <div className="grid grid-cols-2 gap-6">
          <div className="skeleton h-48 rounded-lg" />
          <div className="skeleton h-48 rounded-lg" />
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="max-w-6xl mx-auto text-center py-20">
        <div className="text-red-400 text-lg mb-2">Error</div>
        <div className="text-gray-500 mb-4">{error}</div>
        <Link
          to="/variants"
          className="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg hover:bg-gray-700 transition-colors border border-gray-700"
        >
          Back to Variants
        </Link>
      </div>
    )
  }

  // Build a useful stats object even if variant data is partial
  const stats = {
    post_count: variant?.post_count || posts.length || 0,
    dictionary_size: variant?.dictionary_size || dictionary.length || 0,
    avg_confidence: variant?.avg_confidence || 0,
    decode_progress: variant?.decode_progress || 0,
    fl_label: variant?.fl_label || '',
  }

  const topEntries = [...dictionary]
    .sort((a, b) => (b.confidence || 0) - (a.confidence || 0))
    .slice(0, 15)

  const topUnmapped = unmapped.slice(0, 20)

  return (
    <div className="max-w-6xl mx-auto">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 mb-1 text-sm">
        <Link to="/variants" className="text-gray-500 hover:text-gray-300 transition-colors">
          Variants
        </Link>
        <span className="text-gray-700">/</span>
      </div>

      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-100">{name}</h1>
        {stats.fl_label && (
          <div className="text-gray-500 mt-1">{stats.fl_label}</div>
        )}
        <div className="flex items-center gap-6 mt-3 text-sm text-gray-400">
          <span>{stats.post_count} posts</span>
          <span>{stats.dictionary_size} dictionary entries</span>
          <span>Avg confidence: <ConfidenceBadge confidence={stats.avg_confidence} /></span>
        </div>
        <div className="max-w-md mt-3">
          <ProgressBar value={stats.decode_progress} />
        </div>
      </div>

      {/* Quick links */}
      <div className="flex gap-3 mb-8">
        <Link
          to={`/dictionary/${encodeURIComponent(name)}`}
          className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-sm rounded-lg transition-colors"
        >
          Browse Dictionary
        </Link>
        <Link
          to={`/frequency/${encodeURIComponent(name)}`}
          className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm rounded-lg transition-colors border border-gray-700"
        >
          Frequency Analysis
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top dictionary entries */}
        <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-700/50">
            <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider">
              Top Dictionary Entries
            </h2>
          </div>
          {topEntries.length === 0 ? (
            <div className="p-8 text-center text-gray-600 text-sm">
              No dictionary entries yet.
            </div>
          ) : (
            <div className="divide-y divide-gray-700/50">
              {topEntries.map((entry, i) => (
                <div key={entry.id || i} className="px-4 py-2.5 flex items-center gap-3">
                  <span className="font-mono text-sm text-emerald-400 w-28 truncate">{entry.conlang}</span>
                  <span className="text-gray-400 text-xs">-&gt;</span>
                  <span className="text-sm text-gray-200 flex-1 truncate">{entry.english}</span>
                  <ConfidenceBadge confidence={entry.confidence || 0} />
                  <SignalTag signal={entry.signal_type} />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Top unmapped tokens (quick wins) */}
        <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-700/50">
            <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider">
              Top Unmapped Tokens (Quick Wins)
            </h2>
          </div>
          {topUnmapped.length === 0 ? (
            <div className="p-8 text-center text-gray-600 text-sm">
              No unmapped tokens found. All tokens mapped!
            </div>
          ) : (
            <div className="divide-y divide-gray-700/50">
              {topUnmapped.map((t, i) => {
                const token = typeof t === 'string' ? t : t.token
                const freq = typeof t === 'object' ? (t.frequency || t.count) : null
                return (
                  <Link
                    key={i}
                    to={`/tokens/${encodeURIComponent(name)}/${encodeURIComponent(token)}`}
                    className="px-4 py-2.5 flex items-center justify-between hover:bg-gray-800/50 transition-colors"
                  >
                    <span className="font-mono text-sm text-gray-400">{token}</span>
                    {freq != null && (
                      <span className="text-xs text-gray-600 font-mono">{freq}x</span>
                    )}
                  </Link>
                )
              })}
            </div>
          )}
        </div>
      </div>

      {/* Recent posts */}
      <div className="mt-6 bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
        <div className="px-4 py-3 border-b border-gray-700/50 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider">
            Recent Posts
          </h2>
          <Link
            to={`/posts?variant=${encodeURIComponent(name)}`}
            className="text-xs text-emerald-400 hover:text-emerald-300 transition-colors"
          >
            View all
          </Link>
        </div>
        {posts.length === 0 ? (
          <div className="p-8 text-center text-gray-600 text-sm">
            No posts for this variant.
          </div>
        ) : (
          <div className="divide-y divide-gray-700/50">
            {posts.map((post) => (
              <Link
                key={post.id}
                to={`/posts/${post.id}`}
                className="px-4 py-3 flex items-center justify-between hover:bg-gray-800/50 transition-colors"
              >
                <div>
                  <div className="text-sm text-gray-200 font-medium">{post.title || 'Untitled'}</div>
                  {post.published_date && (
                    <div className="text-xs text-gray-500 mt-0.5">
                      {new Date(post.published_date).toLocaleDateString()}
                    </div>
                  )}
                </div>
                <div className="w-32">
                  <ProgressBar value={post.decode_progress || 0} height="h-1" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
