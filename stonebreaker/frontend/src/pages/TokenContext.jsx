import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  getTokenOccurrences,
  getDictionary,
  createDictionaryEntry,
  updateDictionaryEntry,
} from '../api/client'
import ConfidenceBadge from '../components/ConfidenceBadge'
import SignalTag from '../components/SignalTag'

export default function TokenContext() {
  const { variant, token } = useParams()
  const [occurrences, setOccurrences] = useState([])
  const [currentMapping, setCurrentMapping] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Edit form state
  const [english, setEnglish] = useState('')
  const [confidence, setConfidence] = useState(0.5)
  const [signalType, setSignalType] = useState('manual')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    Promise.all([
      getTokenOccurrences(variant, token).catch(() => []),
      getDictionary({ search: token, variant, limit: 5 }).catch(() => ({ items: [] })),
    ])
      .then(([occData, dictData]) => {
        if (cancelled) return
        setOccurrences(Array.isArray(occData) ? occData : occData?.occurrences || [])

        // Find exact match in dictionary
        const items = dictData?.items || (Array.isArray(dictData) ? dictData : [])
        const match = items.find(
          (d) =>
            d.conlang?.toLowerCase() === token.toLowerCase() &&
            d.variant?.toLowerCase() === variant.toLowerCase()
        )
        if (match) {
          setCurrentMapping(match)
          setEnglish(match.english || '')
          setConfidence(match.confidence || 0.5)
          setSignalType(match.signal_type || 'manual')
          setNotes(match.notes || '')
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.userMessage || 'Failed to load token data.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => { cancelled = true }
  }, [variant, token])

  const handleSave = async () => {
    if (!english.trim()) return
    setSaving(true)
    try {
      const payload = {
        conlang: token,
        english: english.trim(),
        variant,
        confidence,
        signal_type: signalType,
        notes: notes || undefined,
      }
      if (currentMapping?.id) {
        const updated = await updateDictionaryEntry(currentMapping.id, payload)
        setCurrentMapping(updated)
      } else {
        const created = await createDictionaryEntry(payload)
        setCurrentMapping(created)
      }
    } catch (err) {
      console.error('Save failed:', err)
    } finally {
      setSaving(false)
    }
  }

  if (error) {
    return (
      <div className="max-w-4xl mx-auto text-center py-20">
        <div className="text-red-400 text-lg mb-2">Error</div>
        <div className="text-gray-500 mb-4">{error}</div>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto">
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

      {/* Header */}
      <div className="mb-6">
        <div className="flex items-center gap-4">
          <h1 className="text-3xl font-bold font-mono text-emerald-400">{token}</h1>
          {currentMapping && (
            <div className="flex items-center gap-2">
              <span className="text-gray-500">-&gt;</span>
              <span className="text-lg text-gray-200">{currentMapping.english}</span>
              <ConfidenceBadge confidence={currentMapping.confidence || 0} size="md" />
              <SignalTag signal={currentMapping.signal_type} />
            </div>
          )}
        </div>
        <div className="text-sm text-gray-500 mt-1">
          Variant: {variant} | {occurrences.length} occurrences
        </div>
      </div>

      {/* Mapping form */}
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4 mb-6">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">
          {currentMapping ? 'Edit Mapping' : 'Add Mapping'}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-gray-500 mb-1">English meaning</label>
            <input
              type="text"
              value={english}
              onChange={(e) => setEnglish(e.target.value)}
              placeholder="Enter English translation..."
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Signal type</label>
            <select
              value={signalType}
              onChange={(e) => setSignalType(e.target.value)}
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
            >
              <option value="manual">Manual</option>
              <option value="function">Function</option>
              <option value="grammar">Grammar</option>
              <option value="context">Context</option>
              <option value="domain">Domain</option>
              <option value="pattern">Pattern</option>
              <option value="stone">Stone</option>
              <option value="cross_variant">Cross Variant</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">
              Confidence: {Math.round(confidence * 100)}%
            </label>
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={confidence}
              onChange={(e) => setConfidence(parseFloat(e.target.value))}
              className="w-full accent-emerald-500"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Notes</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional notes..."
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
            />
          </div>
        </div>
        <div className="mt-4">
          <button
            onClick={handleSave}
            disabled={saving || !english.trim()}
            className="px-6 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm rounded-lg transition-colors font-medium"
          >
            {saving ? 'Saving...' : currentMapping ? 'Update' : 'Save'}
          </button>
        </div>
      </div>

      {/* Occurrences */}
      <div>
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">
          All Occurrences ({occurrences.length})
        </h2>

        {loading ? (
          <div className="space-y-3">
            {[...Array(5)].map((_, i) => (
              <div key={i} className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4">
                <div className="skeleton h-4 w-48 mb-2" />
                <div className="skeleton h-4 w-full" />
              </div>
            ))}
          </div>
        ) : occurrences.length === 0 ? (
          <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-8 text-center text-gray-500">
            No occurrences found for this token.
          </div>
        ) : (
          <div className="space-y-3">
            {occurrences.map((occ, i) => (
              <div
                key={i}
                className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4 hover:bg-gray-800 transition-colors"
              >
                {/* Post link */}
                {(occ.post_title || occ.post_id) && (
                  <Link
                    to={`/posts/${occ.post_id}`}
                    className="text-sm text-emerald-400 hover:text-emerald-300 font-medium mb-2 block transition-colors"
                  >
                    {occ.post_title || `Post #${occ.post_id}`}
                  </Link>
                )}

                {/* Context snippet */}
                <div className="font-mono text-sm leading-relaxed">
                  {occ.context_before && (
                    <span className="text-gray-500">{occ.context_before} </span>
                  )}
                  <span className="text-emerald-300 bg-emerald-900/30 px-1 py-0.5 rounded font-semibold">
                    {occ.token || token}
                  </span>
                  {occ.context_after && (
                    <span className="text-gray-500"> {occ.context_after}</span>
                  )}
                </div>

                {/* English anchors nearby */}
                {occ.nearby_english && (
                  <div className="mt-2 text-xs">
                    <span className="text-gray-600">Nearby English: </span>
                    <span className="text-amber-400/70">{occ.nearby_english}</span>
                  </div>
                )}

                {/* Section info */}
                {occ.section_index != null && (
                  <div className="mt-1 text-xs text-gray-600">
                    Section {occ.section_index + 1}
                    {occ.position != null && `, position ${occ.position}`}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
