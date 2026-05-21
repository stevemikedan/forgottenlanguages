import { useState, useEffect, useMemo } from 'react'
import { useParams, Link } from 'react-router-dom'
import { getTokenFrequency } from '../api/client'
import ConfidenceBadge from '../components/ConfidenceBadge'

export default function FrequencyAnalysis() {
  const { variant } = useParams()
  const [tokens, setTokens] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [showUnmappedOnly, setShowUnmappedOnly] = useState(false)
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    getTokenFrequency(variant)
      .then((data) => {
        if (!cancelled) setTokens(Array.isArray(data) ? data : data?.tokens || [])
      })
      .catch((err) => {
        if (!cancelled) setError(err.userMessage || 'Failed to load frequency data.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => { cancelled = true }
  }, [variant])

  const maxFrequency = useMemo(() => {
    if (tokens.length === 0) return 1
    return Math.max(...tokens.map((t) => t.frequency || t.count || 1))
  }, [tokens])

  const filtered = useMemo(() => {
    let list = tokens
    if (showUnmappedOnly) {
      list = list.filter((t) => !t.mapped && !t.english)
    }
    if (search) {
      const q = search.toLowerCase()
      list = list.filter(
        (t) =>
          (t.token || '').toLowerCase().includes(q) ||
          (t.english || '').toLowerCase().includes(q)
      )
    }
    return list
  }, [tokens, showUnmappedOnly, search])

  const unmappedCount = useMemo(
    () => tokens.filter((t) => !t.mapped && !t.english).length,
    [tokens]
  )

  if (error) {
    return (
      <div className="max-w-6xl mx-auto text-center py-20">
        <div className="text-red-400 text-lg mb-2">Error</div>
        <div className="text-gray-500 mb-4">{error}</div>
        <Link
          to={`/variants/${encodeURIComponent(variant)}`}
          className="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg hover:bg-gray-700 transition-colors border border-gray-700"
        >
          Back to Variant
        </Link>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 mb-1 text-sm">
        <Link to="/variants" className="text-gray-500 hover:text-gray-300 transition-colors">
          Variants
        </Link>
        <span className="text-gray-700">/</span>
        <Link
          to={`/variants/${encodeURIComponent(variant)}`}
          className="text-gray-500 hover:text-gray-300 transition-colors"
        >
          {variant}
        </Link>
        <span className="text-gray-700">/</span>
      </div>

      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Frequency Analysis</h1>
          <div className="text-sm text-gray-500 mt-0.5">
            {variant} - {tokens.length} unique tokens, {unmappedCount} unmapped
          </div>
        </div>
      </div>

      {/* Controls */}
      <div className="flex flex-wrap gap-4 mb-6 items-center">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search tokens..."
          className="flex-1 min-w-[200px] bg-gray-800/50 border border-gray-700/50 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
        />
        <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
          <input
            type="checkbox"
            checked={showUnmappedOnly}
            onChange={(e) => setShowUnmappedOnly(e.target.checked)}
            className="accent-emerald-500"
          />
          Unmapped only ({unmappedCount})
        </label>
      </div>

      {/* Zipf's law visualization */}
      {!loading && tokens.length > 0 && (
        <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4 mb-6">
          <h2 className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-3">
            Frequency Distribution (Top 50)
          </h2>
          <div className="flex items-end gap-px h-32">
            {tokens.slice(0, 50).map((t, i) => {
              const freq = t.frequency || t.count || 0
              const height = Math.max(2, (freq / maxFrequency) * 100)
              const isMapped = t.mapped || !!t.english
              return (
                <Link
                  key={i}
                  to={`/tokens/${encodeURIComponent(variant)}/${encodeURIComponent(t.token)}`}
                  className="flex-1 flex flex-col items-stretch justify-end group"
                  title={`${t.token}: ${freq}x ${isMapped ? '(mapped)' : '(unmapped)'}`}
                >
                  <div
                    className={`rounded-t transition-all group-hover:opacity-80 ${
                      isMapped ? 'bg-emerald-600' : 'bg-gray-600'
                    }`}
                    style={{ height: `${height}%` }}
                  />
                </Link>
              )
            })}
          </div>
          <div className="flex justify-between mt-1">
            <span className="text-[10px] text-gray-600">Rank 1</span>
            <div className="flex gap-4 text-[10px]">
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded bg-emerald-600 inline-block" /> Mapped
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded bg-gray-600 inline-block" /> Unmapped
              </span>
            </div>
            <span className="text-[10px] text-gray-600">Rank 50</span>
          </div>
        </div>
      )}

      {/* Table */}
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
        {/* Header */}
        <div className="grid grid-cols-[1fr_80px_60px_1fr_80px] gap-4 px-4 py-3 border-b border-gray-700/50 text-xs text-gray-500 uppercase tracking-wider">
          <div>Token</div>
          <div>Count</div>
          <div>Rank</div>
          <div>Mapping</div>
          <div>Confidence</div>
        </div>

        {loading ? (
          <div className="divide-y divide-gray-700/50">
            {[...Array(15)].map((_, i) => (
              <div key={i} className="grid grid-cols-[1fr_80px_60px_1fr_80px] gap-4 px-4 py-3">
                <div className="skeleton h-4 w-24" />
                <div className="skeleton h-4 w-12" />
                <div className="skeleton h-4 w-8" />
                <div className="skeleton h-4 w-20" />
                <div className="skeleton h-4 w-12" />
              </div>
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            {search ? 'No tokens match your search.' : 'No frequency data available.'}
          </div>
        ) : (
          <div className="divide-y divide-gray-700/50 max-h-[600px] overflow-y-auto">
            {filtered.map((t, idx) => {
              const freq = t.frequency || t.count || 0
              const isMapped = t.mapped || !!t.english
              const barWidth = (freq / maxFrequency) * 100
              const isHighPriority = !isMapped && idx < 20

              return (
                <Link
                  key={t.token || idx}
                  to={`/tokens/${encodeURIComponent(variant)}/${encodeURIComponent(t.token)}`}
                  className={`grid grid-cols-[1fr_80px_60px_1fr_80px] gap-4 px-4 py-2.5 hover:bg-gray-800/50 transition-colors items-center ${
                    isHighPriority ? 'bg-amber-900/10 border-l-2 border-l-amber-500' : ''
                  }`}
                >
                  <div className="font-mono text-sm">
                    <span className={isMapped ? 'text-emerald-400' : 'text-gray-400'}>
                      {t.token}
                    </span>
                    {isHighPriority && (
                      <span className="ml-2 text-[10px] text-amber-500 uppercase font-semibold">
                        quick win
                      </span>
                    )}
                  </div>
                  <div className="relative">
                    <div className="text-sm text-gray-300 font-mono relative z-10">
                      {freq}
                    </div>
                    <div
                      className="absolute inset-y-0 left-0 bg-gray-700/30 rounded"
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>
                  <div className="text-xs text-gray-600 font-mono">
                    #{t.rank || idx + 1}
                  </div>
                  <div className="text-sm truncate">
                    {isMapped ? (
                      <span className="text-gray-200">{t.english}</span>
                    ) : (
                      <span className="text-gray-600 italic">unmapped</span>
                    )}
                  </div>
                  <div>
                    {isMapped && <ConfidenceBadge confidence={t.confidence || 0} />}
                  </div>
                </Link>
              )
            })}
          </div>
        )}
      </div>

      {/* Summary */}
      {!loading && tokens.length > 0 && (
        <div className="mt-4 flex gap-6 text-sm text-gray-500">
          <span>Showing {filtered.length} of {tokens.length} tokens</span>
          <span>
            Mapped: {tokens.filter((t) => t.mapped || t.english).length} ({Math.round(
              (tokens.filter((t) => t.mapped || t.english).length / tokens.length) * 100
            )}%)
          </span>
        </div>
      )}
    </div>
  )
}
