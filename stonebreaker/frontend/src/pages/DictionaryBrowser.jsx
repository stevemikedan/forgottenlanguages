import { useState, useEffect, useCallback } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import {
  getDictionary,
  getVariants,
  confirmDictionaryEntry,
  deleteDictionaryEntry,
  exportDictionary,
} from '../api/client'
import ConfidenceBadge from '../components/ConfidenceBadge'
import SignalTag from '../components/SignalTag'

const SIGNAL_TYPES = [
  'function', 'grammar', 'context', 'domain', 'pattern', 'stone', 'cross_variant', 'manual',
]

export default function DictionaryBrowser() {
  const { variant: urlVariant } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()

  const [entries, setEntries] = useState([])
  const [variants, setVariants] = useState([])
  const [totalCount, setTotalCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [search, setSearch] = useState(searchParams.get('q') || '')
  const [variantFilter, setVariantFilter] = useState(urlVariant || searchParams.get('variant') || '')
  const [confirmedFilter, setConfirmedFilter] = useState(searchParams.get('confirmed') || '')
  const [signalFilters, setSignalFilters] = useState([])
  const [sortBy, setSortBy] = useState('confidence')
  const [sortDir, setSortDir] = useState('desc')
  const [page, setPage] = useState(1)
  const [expandedRow, setExpandedRow] = useState(null)
  const [selectedIds, setSelectedIds] = useState(new Set())
  const pageSize = 25

  const fetchEntries = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const params = {
        skip: (page - 1) * pageSize,
        limit: pageSize,
        sort_by: sortBy,
        sort_dir: sortDir,
      }
      if (search) params.search = search
      if (variantFilter) params.variant = variantFilter
      if (confirmedFilter === 'yes') params.confirmed = true
      if (confirmedFilter === 'no') params.confirmed = false
      if (signalFilters.length > 0) params.signal_types = signalFilters.join(',')

      const data = await getDictionary(params)
      setEntries(data.items || (Array.isArray(data) ? data : []))
      setTotalCount(data.total || (Array.isArray(data) ? data.length : 0))
    } catch (err) {
      setError(err.userMessage || 'Failed to load dictionary.')
    } finally {
      setLoading(false)
    }
  }, [page, search, variantFilter, confirmedFilter, signalFilters, sortBy, sortDir])

  useEffect(() => {
    getVariants()
      .then((data) => setVariants(Array.isArray(data) ? data : []))
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (urlVariant) setVariantFilter(urlVariant)
  }, [urlVariant])

  useEffect(() => {
    fetchEntries()
  }, [fetchEntries])

  useEffect(() => {
    const params = {}
    if (search) params.q = search
    if (variantFilter && !urlVariant) params.variant = variantFilter
    if (confirmedFilter) params.confirmed = confirmedFilter
    if (page > 1) params.page = page.toString()
    setSearchParams(params, { replace: true })
  }, [search, variantFilter, confirmedFilter, page, setSearchParams, urlVariant])

  const totalPages = Math.ceil(totalCount / pageSize)

  const toggleSort = (field) => {
    if (sortBy === field) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(field)
      setSortDir('desc')
    }
    setPage(1)
  }

  const SortHeader = ({ field, children }) => (
    <button
      onClick={() => toggleSort(field)}
      className="flex items-center gap-1 text-xs text-gray-500 uppercase tracking-wider hover:text-gray-300 transition-colors"
    >
      {children}
      {sortBy === field && (
        <span className="text-emerald-400">{sortDir === 'asc' ? '\u2191' : '\u2193'}</span>
      )}
    </button>
  )

  const handleConfirmSelected = async () => {
    for (const id of selectedIds) {
      try {
        await confirmDictionaryEntry(id)
      } catch { /* skip */ }
    }
    setSelectedIds(new Set())
    fetchEntries()
  }

  const handleExport = async () => {
    if (!variantFilter) return
    try {
      const data = await exportDictionary(variantFilter)
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `dictionary-${variantFilter}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch { /* ignore */ }
  }

  const toggleSignalFilter = (signal) => {
    setSignalFilters((prev) =>
      prev.includes(signal) ? prev.filter((s) => s !== signal) : [...prev, signal]
    )
    setPage(1)
  }

  const toggleSelectAll = () => {
    if (selectedIds.size === entries.length) {
      setSelectedIds(new Set())
    } else {
      setSelectedIds(new Set(entries.map((e) => e.id)))
    }
  }

  const toggleSelect = (id) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  return (
    <div className="max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Dictionary</h1>
          {urlVariant && (
            <div className="text-sm text-gray-500 mt-0.5">
              Filtered to variant: <span className="text-emerald-400">{urlVariant}</span>
            </div>
          )}
        </div>
        <span className="text-sm text-gray-500">{totalCount} entries</span>
      </div>

      {/* Filters */}
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-4 mb-4 space-y-3">
        <div className="flex flex-wrap gap-4 items-end">
          <div className="flex-1 min-w-[200px]">
            <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1">Search</label>
            <input
              type="text"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1) }}
              placeholder="Search conlang or English..."
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
            />
          </div>

          {!urlVariant && (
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
          )}

          <div className="w-36">
            <label className="block text-xs text-gray-500 uppercase tracking-wider mb-1">Confirmed</label>
            <select
              value={confirmedFilter}
              onChange={(e) => { setConfirmedFilter(e.target.value); setPage(1) }}
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
            >
              <option value="">All</option>
              <option value="yes">Confirmed</option>
              <option value="no">Unconfirmed</option>
            </select>
          </div>
        </div>

        {/* Signal type filter pills */}
        <div className="flex flex-wrap gap-1">
          <span className="text-xs text-gray-500 self-center mr-2">Signals:</span>
          {SIGNAL_TYPES.map((s) => (
            <button
              key={s}
              onClick={() => toggleSignalFilter(s)}
              className={`text-xs px-2 py-1 rounded-full border transition-colors ${
                signalFilters.includes(s)
                  ? 'border-emerald-600 bg-emerald-900/30 text-emerald-400'
                  : 'border-gray-700 text-gray-500 hover:border-gray-600 hover:text-gray-400'
              }`}
            >
              {s.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      {/* Bulk actions */}
      {selectedIds.size > 0 && (
        <div className="bg-emerald-900/20 border border-emerald-700/50 rounded-lg p-3 mb-4 flex items-center gap-4">
          <span className="text-sm text-emerald-400">{selectedIds.size} selected</span>
          <button
            onClick={handleConfirmSelected}
            className="text-xs px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg transition-colors"
          >
            Confirm Selected
          </button>
          {variantFilter && (
            <button
              onClick={handleExport}
              className="text-xs px-3 py-1.5 bg-gray-700 hover:bg-gray-600 text-gray-300 rounded-lg transition-colors"
            >
              Export Variant
            </button>
          )}
          <button
            onClick={() => setSelectedIds(new Set())}
            className="text-xs text-gray-500 hover:text-gray-300 ml-auto transition-colors"
          >
            Clear selection
          </button>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="bg-red-900/20 border border-red-700/50 rounded-lg p-4 mb-4 text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Table */}
      <div className="bg-gray-800/50 rounded-lg border border-gray-700/50 overflow-hidden">
        {/* Header */}
        <div className="grid grid-cols-[32px_1fr_1fr_80px_100px_60px_50px] gap-3 px-4 py-3 border-b border-gray-700/50 items-center">
          <div>
            <input
              type="checkbox"
              checked={entries.length > 0 && selectedIds.size === entries.length}
              onChange={toggleSelectAll}
              className="accent-emerald-500"
            />
          </div>
          <SortHeader field="conlang">Conlang</SortHeader>
          <SortHeader field="english">English</SortHeader>
          <SortHeader field="confidence">Conf.</SortHeader>
          <div className="text-xs text-gray-500 uppercase tracking-wider">Signal</div>
          <SortHeader field="occurrences">Occ.</SortHeader>
          <div className="text-xs text-gray-500 uppercase tracking-wider text-center" title="Confirmed">
            OK
          </div>
        </div>

        {/* Rows */}
        {loading ? (
          <div className="divide-y divide-gray-700/50">
            {[...Array(10)].map((_, i) => (
              <div key={i} className="grid grid-cols-[32px_1fr_1fr_80px_100px_60px_50px] gap-3 px-4 py-3">
                <div />
                <div className="skeleton h-4 w-24" />
                <div className="skeleton h-4 w-28" />
                <div className="skeleton h-4 w-12" />
                <div className="skeleton h-4 w-16" />
                <div className="skeleton h-4 w-8" />
                <div />
              </div>
            ))}
          </div>
        ) : entries.length === 0 ? (
          <div className="p-12 text-center text-gray-500">
            No dictionary entries match your filters.
          </div>
        ) : (
          <div className="divide-y divide-gray-700/50">
            {entries.map((entry) => (
              <div key={entry.id}>
                <div
                  className="grid grid-cols-[32px_1fr_1fr_80px_100px_60px_50px] gap-3 px-4 py-3 hover:bg-gray-800/50 cursor-pointer transition-colors items-center"
                  onClick={() => setExpandedRow(expandedRow === entry.id ? null : entry.id)}
                >
                  <div onClick={(e) => e.stopPropagation()}>
                    <input
                      type="checkbox"
                      checked={selectedIds.has(entry.id)}
                      onChange={() => toggleSelect(entry.id)}
                      className="accent-emerald-500"
                    />
                  </div>
                  <div className="font-mono text-sm text-emerald-400 truncate">
                    {entry.conlang}
                  </div>
                  <div className="text-sm text-gray-200 truncate">
                    {entry.english}
                  </div>
                  <div>
                    <ConfidenceBadge confidence={entry.confidence || 0} />
                  </div>
                  <div>
                    <SignalTag signal={entry.signal_type} />
                  </div>
                  <div className="text-sm text-gray-500 font-mono text-center">
                    {entry.occurrences ?? '-'}
                  </div>
                  <div className="text-center">
                    {entry.confirmed ? (
                      <span className="text-green-400" title="Confirmed">&#10003;</span>
                    ) : (
                      <span className="text-gray-700">-</span>
                    )}
                  </div>
                </div>

                {/* Expanded row */}
                {expandedRow === entry.id && (
                  <div className="px-4 py-3 bg-gray-900/50 border-t border-gray-700/50">
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <div className="text-xs text-gray-500 uppercase tracking-wider mb-1">Details</div>
                        <div className="space-y-1 text-sm">
                          <div>
                            <span className="text-gray-500">Variant: </span>
                            <span className="text-gray-300">{entry.variant}</span>
                          </div>
                          {entry.notes && (
                            <div>
                              <span className="text-gray-500">Notes: </span>
                              <span className="text-gray-300">{entry.notes}</span>
                            </div>
                          )}
                          {entry.created_at && (
                            <div>
                              <span className="text-gray-500">Created: </span>
                              <span className="text-gray-400">
                                {new Date(entry.created_at).toLocaleString()}
                              </span>
                            </div>
                          )}
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-gray-500 uppercase tracking-wider mb-1">Actions</div>
                        <div className="flex gap-2">
                          {!entry.confirmed && (
                            <button
                              onClick={async (e) => {
                                e.stopPropagation()
                                await confirmDictionaryEntry(entry.id)
                                fetchEntries()
                              }}
                              className="text-xs px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg transition-colors"
                            >
                              Confirm
                            </button>
                          )}
                          <button
                            onClick={async (e) => {
                              e.stopPropagation()
                              if (confirm('Delete this dictionary entry?')) {
                                await deleteDictionaryEntry(entry.id)
                                fetchEntries()
                              }
                            }}
                            className="text-xs px-3 py-1.5 bg-red-900/30 hover:bg-red-900/50 text-red-400 rounded-lg transition-colors border border-red-700/50"
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            ))}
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
