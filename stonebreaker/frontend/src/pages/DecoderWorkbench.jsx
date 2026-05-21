import { useState, useEffect, useCallback, useMemo } from 'react'
import { useParams, Link } from 'react-router-dom'
import {
  getPost,
  getPostDecoded,
  getTokenOccurrences,
  getCandidates,
  createDictionaryEntry,
  updateDictionaryEntry,
  getStoneMatches,
  getAIStatus,
  suggestToken,
  approximateSection,
  addSectionNote,
} from '../api/client'
import ProgressBar from '../components/ProgressBar'
import ConfidenceBadge from '../components/ConfidenceBadge'
import SignalTag from '../components/SignalTag'
import TokenHighlight from '../components/TokenHighlight'

const VIEW_MODES = ['Raw', 'Decoded', 'Interlinear', 'Side-by-Side', 'Approximation']

// ---------------------------------------------------------------------------
// Token panel (slides in from right)
// ---------------------------------------------------------------------------
function TokenPanel({
  token,
  variant,
  onClose,
  onSaved,
  aiAvailable,
}) {
  const [occurrences, setOccurrences] = useState([])
  const [candidates, setCandidates] = useState([])
  const [loadingOcc, setLoadingOcc] = useState(false)
  const [loadingCand, setLoadingCand] = useState(false)
  const [english, setEnglish] = useState(token?.mapping || '')
  const [confidence, setConfidence] = useState(token?.confidence || 0.5)
  const [signalType, setSignalType] = useState('manual')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [aiSuggestion, setAiSuggestion] = useState(null)
  const [aiLoading, setAiLoading] = useState(false)
  const [aiReasoningOpen, setAiReasoningOpen] = useState(false)

  const handleAISuggest = async () => {
    if (!token?.token || !variant) return
    setAiLoading(true)
    setAiSuggestion(null)
    try {
      const result = await suggestToken({ token: token.token, variant })
      setAiSuggestion(result)
    } catch (err) {
      setAiSuggestion({ error: err.userMessage || 'AI suggestion failed' })
    } finally {
      setAiLoading(false)
    }
  }

  const acceptAISuggestion = () => {
    if (!aiSuggestion || !aiSuggestion.english) return
    setEnglish(aiSuggestion.english)
    setConfidence(aiSuggestion.confidence || 0.5)
    setSignalType('ai')
    setNotes(aiSuggestion.reasoning || '')
  }

  useEffect(() => {
    if (!token?.token || !variant) return
    setEnglish(token.mapping || '')
    setConfidence(token.confidence || 0.5)
    setAiSuggestion(null)

    setLoadingOcc(true)
    getTokenOccurrences(variant, token.token)
      .then((data) => setOccurrences(Array.isArray(data) ? data : data?.occurrences || []))
      .catch(() => setOccurrences([]))
      .finally(() => setLoadingOcc(false))

    setLoadingCand(true)
    getCandidates(variant, token.token)
      .then((data) => setCandidates(Array.isArray(data) ? data : []))
      .catch(() => setCandidates([]))
      .finally(() => setLoadingCand(false))
  }, [token, variant])

  const handleSave = async () => {
    if (!english.trim()) return
    setSaving(true)
    try {
      const payload = {
        conlang: token.token,
        english: english.trim(),
        variant,
        confidence,
        signal_type: signalType,
        notes: notes || undefined,
      }
      if (token.entryId) {
        await updateDictionaryEntry(token.entryId, payload)
      } else {
        await createDictionaryEntry(payload)
      }
      if (onSaved) onSaved()
    } catch (err) {
      console.error('Save failed:', err)
    } finally {
      setSaving(false)
    }
  }

  if (!token) return null

  return (
    <div className="fixed right-0 top-14 bottom-0 w-96 bg-gray-950 border-l border-gray-800 z-50 flex flex-col shadow-2xl overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-gray-800 shrink-0">
        <div>
          <div className="font-mono text-lg text-emerald-400">{token.token}</div>
          <div className="text-xs text-gray-500 mt-0.5">{variant}</div>
        </div>
        <button
          onClick={onClose}
          className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-gray-800 text-gray-500 hover:text-gray-300 transition-colors"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-5 h-5">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </button>
      </div>

      {/* Scrollable content */}
      <div className="flex-1 overflow-y-auto">
        {/* Current mapping */}
        {token.mapping && (
          <div className="p-4 border-b border-gray-800">
            <div className="text-xs text-gray-500 uppercase tracking-wider mb-1">Current Mapping</div>
            <div className="flex items-center gap-2">
              <span className="text-gray-200">{token.mapping}</span>
              <ConfidenceBadge confidence={token.confidence || 0} />
            </div>
          </div>
        )}

        {/* AI Suggest */}
        {aiAvailable && (
          <div className="p-4 border-b border-gray-800">
            {!aiSuggestion && !aiLoading && (
              <button
                onClick={handleAISuggest}
                className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm rounded-lg transition-colors font-medium flex items-center justify-center gap-2"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
                  <path d="M12 2L2 7l10 5 10-5-10-5z" />
                  <path d="M2 17l10 5 10-5" />
                  <path d="M2 12l10 5 10-5" />
                </svg>
                AI Suggest
              </button>
            )}
            {aiLoading && (
              <div className="text-sm text-indigo-300 text-center py-2 animate-pulse">
                Analyzing token...
              </div>
            )}
            {aiSuggestion && !aiSuggestion.error && (
              <div className="bg-indigo-900/20 border border-indigo-700/50 rounded-lg p-3">
                <div className="text-[10px] uppercase tracking-widest text-indigo-400 font-semibold mb-2">
                  AI Suggestion
                </div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-indigo-200 font-medium">{aiSuggestion.english || '(no suggestion)'}</span>
                  {aiSuggestion.confidence != null && (
                    <span className="text-xs text-indigo-400">
                      {Math.round((aiSuggestion.confidence || 0) * 100)}%
                    </span>
                  )}
                </div>
                {aiSuggestion.pos_guess && (
                  <div className="text-xs text-indigo-400/70 mb-2">POS: {aiSuggestion.pos_guess}</div>
                )}
                {aiSuggestion.alternatives?.length > 0 && (
                  <div className="text-xs text-gray-500 mb-2">
                    Alternatives: {aiSuggestion.alternatives.join(', ')}
                  </div>
                )}
                {aiSuggestion.reasoning && (
                  <div className="mb-2">
                    <button
                      onClick={() => setAiReasoningOpen(!aiReasoningOpen)}
                      className="text-xs text-indigo-400 hover:text-indigo-300 transition-colors"
                    >
                      {aiReasoningOpen ? 'Hide reasoning' : 'Show reasoning'}
                    </button>
                    {aiReasoningOpen && (
                      <div className="text-xs text-gray-400 mt-1 leading-relaxed bg-gray-900/50 rounded p-2">
                        {aiSuggestion.reasoning}
                      </div>
                    )}
                  </div>
                )}
                {aiSuggestion.model_used && (
                  <div className="text-[10px] text-gray-600 mb-2">Model: {aiSuggestion.model_used}</div>
                )}
                <div className="flex gap-2">
                  <button
                    onClick={acceptAISuggestion}
                    disabled={!aiSuggestion.english}
                    className="flex-1 py-1.5 bg-indigo-600 hover:bg-indigo-500 disabled:bg-gray-700 disabled:text-gray-500 text-white text-xs rounded-lg transition-colors font-medium"
                  >
                    Accept
                  </button>
                  <button
                    onClick={() => setAiSuggestion(null)}
                    className="flex-1 py-1.5 bg-gray-700 hover:bg-gray-600 text-gray-300 text-xs rounded-lg transition-colors"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
            )}
            {aiSuggestion?.error && (
              <div className="text-xs text-red-400 bg-red-900/20 border border-red-700/50 rounded-lg p-3">
                {aiSuggestion.error}
                <button
                  onClick={() => setAiSuggestion(null)}
                  className="block mt-2 text-gray-400 hover:text-gray-300"
                >
                  Dismiss
                </button>
              </div>
            )}
          </div>
        )}

        {/* Edit form */}
        <div className="p-4 border-b border-gray-800">
          <div className="text-xs text-gray-500 uppercase tracking-wider mb-3">
            {token.mapping ? 'Edit Mapping' : 'Add Mapping'}
          </div>
          <div className="space-y-3">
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
              <label className="block text-xs text-gray-500 mb-1">Signal type</label>
              <select
                value={signalType}
                onChange={(e) => setSignalType(e.target.value)}
                className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
              >
                <option value="manual">Manual</option>
                <option value="ai">AI</option>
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
              <label className="block text-xs text-gray-500 mb-1">Notes</label>
              <textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                rows={2}
                placeholder="Optional notes..."
                className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600 resize-none"
              />
            </div>
            <button
              onClick={handleSave}
              disabled={saving || !english.trim()}
              className="w-full py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm rounded-lg transition-colors font-medium"
            >
              {saving ? 'Saving...' : token.mapping ? 'Update Mapping' : 'Save Mapping'}
            </button>
          </div>
        </div>

        {/* Candidates */}
        <div className="p-4 border-b border-gray-800">
          <div className="text-xs text-gray-500 uppercase tracking-wider mb-2">
            Alternative Candidates
          </div>
          {loadingCand ? (
            <div className="space-y-2">
              <div className="skeleton h-8 w-full" />
              <div className="skeleton h-8 w-full" />
            </div>
          ) : candidates.length === 0 ? (
            <div className="text-xs text-gray-600">No candidates found.</div>
          ) : (
            <div className="space-y-1">
              {candidates.map((c, i) => (
                <div
                  key={c.id || i}
                  className="flex items-center gap-2 p-2 rounded bg-gray-900/50 hover:bg-gray-800 transition-colors"
                >
                  <span className="text-sm text-gray-200 flex-1">{c.english}</span>
                  <ConfidenceBadge confidence={c.confidence || 0} />
                  <SignalTag signal={c.signal_type} />
                  <button
                    onClick={() => {
                      setEnglish(c.english)
                      setConfidence(c.confidence || 0.5)
                      if (c.signal_type) setSignalType(c.signal_type)
                    }}
                    className="text-xs text-emerald-400 hover:text-emerald-300 px-2 py-1 rounded border border-emerald-700/50 hover:bg-emerald-900/20 transition-colors"
                  >
                    Use
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Occurrences */}
        <div className="p-4">
          <div className="text-xs text-gray-500 uppercase tracking-wider mb-2">
            All Occurrences ({occurrences.length})
          </div>
          {loadingOcc ? (
            <div className="space-y-2">
              <div className="skeleton h-12 w-full" />
              <div className="skeleton h-12 w-full" />
              <div className="skeleton h-12 w-full" />
            </div>
          ) : occurrences.length === 0 ? (
            <div className="text-xs text-gray-600">No occurrences found.</div>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {occurrences.map((occ, i) => (
                <div key={i} className="p-2 rounded bg-gray-900/50 border border-gray-800">
                  {occ.post_title && (
                    <Link
                      to={`/posts/${occ.post_id}`}
                      className="text-xs text-emerald-400 hover:text-emerald-300 block mb-1"
                    >
                      {occ.post_title}
                    </Link>
                  )}
                  <div className="text-xs text-gray-400 font-mono leading-relaxed">
                    {occ.context_before && (
                      <span className="text-gray-600">{occ.context_before} </span>
                    )}
                    <span className="text-emerald-300 bg-emerald-900/30 px-1 rounded">
                      {occ.token || token.token}
                    </span>
                    {occ.context_after && (
                      <span className="text-gray-600"> {occ.context_after}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Section renderers
// ---------------------------------------------------------------------------
function EnglishQuoteSection({ section }) {
  return (
    <div className="bg-amber-900/20 border-l-4 border-amber-500 rounded-r-lg p-4 my-3">
      <div className="text-[10px] uppercase tracking-widest text-amber-500/70 font-semibold mb-2">
        English Original
      </div>
      <div className="text-amber-200/90 leading-relaxed whitespace-pre-wrap">
        {section.raw_text || section.text}
      </div>
    </div>
  )
}

function BibliographySection({ section }) {
  return (
    <div className="bg-gray-800/40 border-l-4 border-gray-600 rounded-r-lg p-4 my-3">
      <div className="text-[10px] uppercase tracking-widest text-gray-500 font-semibold mb-2">
        Bibliography
      </div>
      <div className="text-gray-400 text-sm leading-relaxed whitespace-pre-wrap font-mono">
        {section.raw_text || section.text}
      </div>
    </div>
  )
}

function ImageSection({ section }) {
  return (
    <div className="my-3 bg-gray-800/30 rounded-lg border border-gray-700/50 p-4 text-center">
      {section.image_url ? (
        <img
          src={section.image_url}
          alt={section.caption || 'Post image'}
          className="max-w-full h-auto rounded mx-auto"
          loading="lazy"
        />
      ) : (
        <div className="text-gray-600 py-8">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1" className="w-12 h-12 mx-auto mb-2 text-gray-700">
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <circle cx="8.5" cy="8.5" r="1.5" />
            <polyline points="21,15 16,10 5,21" />
          </svg>
          <span className="text-sm">[Image]</span>
        </div>
      )}
      {section.caption && (
        <div className="text-xs text-gray-500 mt-2">{section.caption}</div>
      )}
    </div>
  )
}

function TitleSection({ section }) {
  return (
    <div className="my-4">
      <h2 className="text-xl font-bold text-gray-100">
        {section.raw_text || section.text}
      </h2>
    </div>
  )
}

// Parse decoded text to identify mapped tokens (wrapped in markers) and unmapped tokens
function parseDecodedTokens(rawText, decodedText, tokenMap) {
  if (!rawText) return []

  const rawTokens = rawText.split(/(\s+)/)
  const tokens = []

  for (const part of rawTokens) {
    if (/^\s+$/.test(part)) {
      tokens.push({ type: 'space', text: part })
    } else {
      const cleanToken = part.replace(/[.,;:!?'"()\[\]{}]/g, '').toLowerCase()
      const mapping = tokenMap?.[cleanToken] || tokenMap?.[part.toLowerCase()]
      if (mapping) {
        tokens.push({
          type: 'token',
          raw: part,
          mapping: mapping.english,
          confidence: mapping.confidence,
          entryId: mapping.id,
          signal: mapping.signal_type,
        })
      } else {
        tokens.push({ type: 'token', raw: part, mapping: null, confidence: null })
      }
    }
  }

  return tokens
}

function ConlangSection({ section, viewMode, tokenMap, onTokenClick, variant, aiAvailable, postId, onApproximationGenerated }) {
  const [approxLoading, setApproxLoading] = useState(false)
  const [approxError, setApproxError] = useState(null)

  const rawText = section.raw_text || section.text || ''
  const decodedText = section.decoded_text || ''
  const approximation = section.ai_approximation || ''
  const sectionConfidence = section.confidence
  const apiTokens = section.tokens || []

  const handleGenerateApproximation = async () => {
    if (!section.id || !variant) return
    setApproxLoading(true)
    setApproxError(null)
    try {
      const result = await approximateSection({
        section_id: section.id,
        post_id: postId,
        variant,
      })
      if (result?.approximation) {
        await addSectionNote(postId, section.id, { ai_approximation: result.approximation })
        if (onApproximationGenerated) onApproximationGenerated()
      }
    } catch (err) {
      setApproxError(err.userMessage || 'Failed to generate approximation')
    } finally {
      setApproxLoading(false)
    }
  }

  const tokens = useMemo(
    () => parseDecodedTokens(rawText, decodedText, tokenMap),
    [rawText, decodedText, tokenMap]
  )

  const renderRawTokens = () => (
    <div className="font-mono text-sm leading-relaxed">
      {tokens.map((t, i) => {
        if (t.type === 'space') return <span key={i}>{t.text}</span>
        return (
          <TokenHighlight
            key={i}
            token={t.raw}
            mapping={t.mapping}
            confidence={t.confidence}
            onClick={() =>
              onTokenClick({
                token: t.raw,
                mapping: t.mapping,
                confidence: t.confidence,
                entryId: t.entryId,
                variant,
              })
            }
          />
        )
      })}
    </div>
  )

  const renderDecodedTokens = () => (
    <div className="text-sm leading-relaxed">
      {tokens.map((t, i) => {
        if (t.type === 'space') return <span key={i}>{t.text}</span>
        if (t.mapping) {
          return (
            <span
              key={i}
              className="text-green-300 bg-green-900/20 px-0.5 rounded cursor-pointer hover:bg-green-900/40 transition-colors"
              title={`${t.raw} -> ${t.mapping}`}
              onClick={() =>
                onTokenClick({
                  token: t.raw,
                  mapping: t.mapping,
                  confidence: t.confidence,
                  entryId: t.entryId,
                  variant,
                })
              }
            >
              {t.mapping}
            </span>
          )
        }
        return (
          <span
            key={i}
            className="text-gray-500 italic underline decoration-dashed decoration-gray-700 cursor-pointer hover:text-gray-300 transition-colors font-mono"
            onClick={() =>
              onTokenClick({ token: t.raw, mapping: null, confidence: null, variant })
            }
          >
            {t.raw}
          </span>
        )
      })}
    </div>
  )

  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700/50 p-4 my-3 relative">
      {sectionConfidence != null && (
        <div className="absolute top-3 right-3">
          <ConfidenceBadge confidence={sectionConfidence} />
        </div>
      )}

      {viewMode === 'Raw' && renderRawTokens()}

      {viewMode === 'Decoded' && renderDecodedTokens()}

      {viewMode === 'Side-by-Side' && (
        <div className="grid grid-cols-2 gap-4">
          <div>
            <div className="text-[10px] uppercase tracking-widest text-gray-500 font-semibold mb-2">
              Raw
            </div>
            {renderRawTokens()}
          </div>
          <div className="border-l border-gray-700 pl-4">
            <div className="text-[10px] uppercase tracking-widest text-gray-500 font-semibold mb-2">
              Decoded
            </div>
            {renderDecodedTokens()}
          </div>
        </div>
      )}

      {viewMode === 'Interlinear' && (
        <div className="flex flex-wrap gap-1">
          {apiTokens.map((t, i) => {
            const mapped = t.english != null
            return (
              <div
                key={i}
                className={`flex flex-col items-center px-2 py-1.5 rounded cursor-pointer transition-colors ${
                  mapped
                    ? 'bg-green-900/20 hover:bg-green-900/40 border border-green-700/30'
                    : 'bg-gray-800/50 hover:bg-gray-700/50 border border-gray-700/30'
                }`}
                onClick={() =>
                  onTokenClick({
                    token: t.raw,
                    mapping: t.english,
                    confidence: t.confidence,
                    entryId: t.entry_id,
                    variant,
                  })
                }
              >
                <span className="font-mono text-sm text-gray-200">{t.raw}</span>
                <span
                  className={`text-xs mt-0.5 ${
                    mapped ? 'text-green-300 font-medium' : 'text-gray-600'
                  }`}
                >
                  {mapped ? t.english : '---'}
                </span>
              </div>
            )
          })}
        </div>
      )}

      {viewMode === 'Approximation' && (
        <div>
          <div className="text-[10px] uppercase tracking-widest text-gray-500 font-semibold mb-2">
            AI Approximation
          </div>
          {approximation ? (
            <div className="text-gray-300 leading-relaxed whitespace-pre-wrap">
              {approximation}
            </div>
          ) : (
            <div>
              <div className="text-gray-600 italic mb-3">No AI approximation available for this section.</div>
              {aiAvailable && section.id && (
                <div>
                  <button
                    onClick={handleGenerateApproximation}
                    disabled={approxLoading}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm rounded-lg transition-colors font-medium flex items-center gap-2"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
                      <path d="M12 2L2 7l10 5 10-5-10-5z" />
                      <path d="M2 17l10 5 10-5" />
                      <path d="M2 12l10 5 10-5" />
                    </svg>
                    {approxLoading ? 'Generating...' : 'Generate Approximation'}
                  </button>
                  {approxError && (
                    <div className="mt-2 text-xs text-red-400">{approxError}</div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Right sidebar
// ---------------------------------------------------------------------------
function RightSidebar({ post, tokenMap, stoneMatches, open, onToggle }) {
  if (!open) return null

  const mappings = tokenMap ? Object.entries(tokenMap) : []

  return (
    <div className="w-72 shrink-0 bg-gray-950 border-l border-gray-800 overflow-y-auto">
      {/* Post Dictionary */}
      <div className="p-4 border-b border-gray-800">
        <div className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-2">
          Post Dictionary ({mappings.length})
        </div>
        {mappings.length === 0 ? (
          <div className="text-xs text-gray-600">No mappings yet.</div>
        ) : (
          <div className="space-y-1 max-h-60 overflow-y-auto">
            {mappings.map(([token, data]) => (
              <div key={token} className="flex items-center justify-between text-xs py-1">
                <span className="font-mono text-emerald-400 truncate mr-2">{token}</span>
                <span className="text-gray-400 truncate">{data.english}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Stone Matches */}
      <div className="p-4 border-b border-gray-800">
        <div className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-2">
          Stone Candidates
        </div>
        {(!stoneMatches || stoneMatches.length === 0) ? (
          <div className="text-xs text-gray-600">No stone matches.</div>
        ) : (
          <div className="space-y-2">
            {stoneMatches.map((s, i) => (
              <Link
                key={s.id || i}
                to={`/stones/${s.id || s.stone_id}`}
                className="block p-2 rounded bg-gray-900/50 hover:bg-gray-800 transition-colors text-xs"
              >
                <div className="text-gray-200 font-medium">{s.title}</div>
                {s.match_score != null && (
                  <div className="text-gray-500 mt-0.5">Score: {Math.round(s.match_score * 100)}%</div>
                )}
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Post info */}
      <div className="p-4">
        <div className="text-xs text-gray-500 uppercase tracking-wider font-semibold mb-2">
          Post Info
        </div>
        <div className="space-y-2 text-xs">
          {post?.published_date && (
            <div>
              <span className="text-gray-500">Date: </span>
              <span className="text-gray-300">{new Date(post.published_date).toLocaleDateString()}</span>
            </div>
          )}
          {post?.source_url && (
            <div>
              <span className="text-gray-500">Source: </span>
              <a
                href={post.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-emerald-400 hover:text-emerald-300 break-all"
              >
                View original
              </a>
            </div>
          )}
          {post?.fl_post_id && (
            <div>
              <span className="text-gray-500">FL ID: </span>
              <span className="text-gray-400 font-mono">{post.fl_post_id}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main DecoderWorkbench
// ---------------------------------------------------------------------------
export default function DecoderWorkbench() {
  const { id } = useParams()
  const [post, setPost] = useState(null)
  const [decoded, setDecoded] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [viewMode, setViewMode] = useState('Decoded')
  const [selectedToken, setSelectedToken] = useState(null)
  const [rightSidebarOpen, setRightSidebarOpen] = useState(true)
  const [stoneMatches, setStoneMatches] = useState([])
  const [aiAvailable, setAiAvailable] = useState(false)

  // Check AI availability on mount
  useEffect(() => {
    getAIStatus()
      .then((status) => {
        if (status?.initialized) {
          const anyRoleAvailable = Object.values(status.roles || {}).some((r) => r.available)
          setAiAvailable(anyRoleAvailable)
        }
      })
      .catch(() => setAiAvailable(false))
  }, [])

  const fetchData = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const [postData, decodedData] = await Promise.all([
        getPost(id),
        getPostDecoded(id).catch(() => null),
      ])

      setPost(postData)
      setDecoded(decodedData)

      // Fetch stone matches
      getStoneMatches(id)
        .then((data) => setStoneMatches(Array.isArray(data) ? data : []))
        .catch(() => setStoneMatches([]))
    } catch (err) {
      setError(err.userMessage || 'Failed to load post.')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    fetchData()
  }, [fetchData])

  // Build token map from decoded data
  const tokenMap = useMemo(() => {
    if (!decoded?.token_map && !decoded?.dictionary) return {}
    return decoded.token_map || decoded.dictionary || {}
  }, [decoded])

  // Determine the primary variant
  const primaryVariant = useMemo(() => {
    if (post?.variants?.length > 0) return post.variants[0]
    if (post?.variant) return post.variant
    if (decoded?.variant) return decoded.variant
    return 'unknown'
  }, [post, decoded])

  // Get sections
  const sections = useMemo(() => {
    if (decoded?.sections) return decoded.sections
    if (post?.sections) return post.sections
    return []
  }, [decoded, post])

  const handleTokenClick = (tokenData) => {
    setSelectedToken(tokenData)
  }

  const handleTokenSaved = () => {
    // Re-fetch decoded data to reflect new mapping
    getPostDecoded(id)
      .then((data) => setDecoded(data))
      .catch(() => {})
    setSelectedToken(null)
  }

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto">
        <div className="skeleton h-8 w-96 mb-4" />
        <div className="skeleton h-4 w-48 mb-6" />
        <div className="skeleton h-2 w-full mb-8" />
        <div className="space-y-4">
          <div className="skeleton h-32 w-full rounded-lg" />
          <div className="skeleton h-48 w-full rounded-lg" />
          <div className="skeleton h-32 w-full rounded-lg" />
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="max-w-6xl mx-auto text-center py-20">
        <div className="text-red-400 text-lg mb-2">Error Loading Post</div>
        <div className="text-gray-500 mb-4">{error}</div>
        <Link
          to="/posts"
          className="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg hover:bg-gray-700 transition-colors border border-gray-700"
        >
          Back to Posts
        </Link>
      </div>
    )
  }

  if (!post) {
    return (
      <div className="max-w-6xl mx-auto text-center py-20">
        <div className="text-gray-500">Post not found.</div>
      </div>
    )
  }

  return (
    <div className="flex h-full -m-6">
      {/* Main content */}
      <div className="flex-1 overflow-y-auto p-6">
        {/* Header */}
        <div className="mb-6">
          <div className="flex items-center gap-2 mb-1">
            <Link to="/posts" className="text-gray-500 hover:text-gray-300 text-sm transition-colors">
              Posts
            </Link>
            <span className="text-gray-700">/</span>
          </div>
          <h1 className="text-2xl font-bold text-gray-100 mb-2">
            {post.title || 'Untitled Post'}
          </h1>
          <div className="flex items-center gap-3 mb-4 flex-wrap">
            {post.published_date && (
              <span className="text-sm text-gray-500">
                {new Date(post.published_date).toLocaleDateString()}
              </span>
            )}
            {(post.variants || [post.variant]).filter(Boolean).map((v) => (
              <Link
                key={v}
                to={`/variants/${encodeURIComponent(v)}`}
                className="text-xs bg-emerald-900/30 text-emerald-400 px-2 py-0.5 rounded-full border border-emerald-700/50 hover:bg-emerald-900/50 transition-colors"
              >
                {v}
              </Link>
            ))}
          </div>

          {/* Progress bar */}
          <div className="max-w-md">
            <ProgressBar value={decoded?.decode_progress || post.decode_progress || 0} />
          </div>
        </div>

        {/* View mode toggles */}
        <div className="flex items-center gap-1 mb-6 bg-gray-800/50 rounded-lg p-1 w-fit border border-gray-700/50">
          {VIEW_MODES.map((mode) => (
            <button
              key={mode}
              onClick={() => setViewMode(mode)}
              className={`px-4 py-1.5 text-sm rounded-md transition-colors font-medium ${
                viewMode === mode
                  ? 'bg-emerald-600 text-white'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-gray-700/50'
              }`}
            >
              {mode}
            </button>
          ))}

          {/* Toggle right sidebar */}
          <div className="border-l border-gray-700 ml-2 pl-2">
            <button
              onClick={() => setRightSidebarOpen(!rightSidebarOpen)}
              className={`px-3 py-1.5 text-sm rounded-md transition-colors ${
                rightSidebarOpen
                  ? 'text-emerald-400 bg-emerald-900/20'
                  : 'text-gray-500 hover:text-gray-300'
              }`}
              title={rightSidebarOpen ? 'Hide sidebar' : 'Show sidebar'}
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-4 h-4">
                <rect x="3" y="3" width="18" height="18" rx="2" />
                <line x1="15" y1="3" x2="15" y2="21" />
              </svg>
            </button>
          </div>
        </div>

        {/* Sections */}
        <div className="max-w-4xl">
          {sections.length === 0 ? (
            <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-12 text-center">
              <div className="text-gray-500">No sections found for this post.</div>
              <div className="text-gray-600 text-sm mt-1">The post may need to be re-ingested.</div>
            </div>
          ) : (
            sections.map((section, idx) => {
              const sType = section.section_type || section.type || 'conlang'

              if (sType === 'english_quote' || sType === 'english') {
                return <EnglishQuoteSection key={idx} section={section} />
              }
              if (sType === 'bibliography') {
                return <BibliographySection key={idx} section={section} />
              }
              if (sType === 'image') {
                return <ImageSection key={idx} section={section} />
              }
              if (sType === 'title') {
                return <TitleSection key={idx} section={section} />
              }

              // Default: conlang section
              return (
                <ConlangSection
                  key={idx}
                  section={section}
                  viewMode={viewMode}
                  tokenMap={tokenMap}
                  onTokenClick={handleTokenClick}
                  variant={primaryVariant}
                  aiAvailable={aiAvailable}
                  postId={post.id}
                  onApproximationGenerated={fetchData}
                />
              )
            })
          )}
        </div>
      </div>

      {/* Right sidebar */}
      <RightSidebar
        post={post}
        tokenMap={tokenMap}
        stoneMatches={stoneMatches}
        open={rightSidebarOpen}
        onToggle={() => setRightSidebarOpen(!rightSidebarOpen)}
      />

      {/* Token interaction panel */}
      {selectedToken && (
        <TokenPanel
          token={selectedToken}
          variant={selectedToken.variant || primaryVariant}
          onClose={() => setSelectedToken(null)}
          onSaved={handleTokenSaved}
          aiAvailable={aiAvailable}
        />
      )}
    </div>
  )
}
