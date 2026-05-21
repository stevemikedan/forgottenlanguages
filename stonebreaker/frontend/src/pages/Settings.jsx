import { useState, useEffect } from 'react'
import {
  triggerIngest,
  getVariants,
  exportDictionary,
  importDictionary,
  getAIStatus,
  updateAIProvider,
  updateAIRole,
} from '../api/client'

export default function Settings() {
  const [variants, setVariants] = useState([])
  const [loading, setLoading] = useState(false)

  // Ingest controls
  const [ingestVariant, setIngestVariant] = useState('')
  const [ingestUrl, setIngestUrl] = useState('')
  const [ingestStatus, setIngestStatus] = useState(null)
  const [ingesting, setIngesting] = useState(false)

  // Import/export
  const [exportVariant, setExportVariant] = useState('')
  const [importFile, setImportFile] = useState(null)
  const [importStatus, setImportStatus] = useState(null)
  const [importing, setImporting] = useState(false)

  // API config
  const [apiUrl, setApiUrl] = useState(
    () => localStorage.getItem('stonebreaker_api_url') || '/api'
  )

  // AI provider state
  const [aiStatus, setAiStatus] = useState(null)
  const [aiLoading, setAiLoading] = useState(false)
  const [aiKeys, setAiKeys] = useState({ anthropic: '', openai: '', google: '' })
  const [aiUrls, setAiUrls] = useState({ ollama: 'http://localhost:11434', vllm: '', lmstudio: '' })
  const [aiModels, setAiModels] = useState({ anthropic: '', openai: '', google: '', ollama: '', vllm: '', lmstudio: '' })
  const [aiTestStatus, setAiTestStatus] = useState({})

  // Display preferences
  const [defaultViewMode, setDefaultViewMode] = useState(
    () => localStorage.getItem('stonebreaker_view_mode') || 'Decoded'
  )
  const [sidebarDefault, setSidebarDefault] = useState(
    () => localStorage.getItem('stonebreaker_sidebar') !== 'closed'
  )

  const fetchAIStatus = () => {
    setAiLoading(true)
    getAIStatus()
      .then((data) => {
        setAiStatus(data)
        // Populate model fields from status
        if (data?.providers) {
          const models = {}
          for (const [name, info] of Object.entries(data.providers)) {
            models[name] = info.model || ''
          }
          setAiModels((prev) => ({ ...prev, ...models }))
          // Populate base URLs for local providers
          const urls = {}
          for (const name of ['ollama', 'vllm', 'lmstudio']) {
            if (data.providers[name]?.base_url) {
              urls[name] = data.providers[name].base_url
            }
          }
          if (Object.keys(urls).length) setAiUrls((prev) => ({ ...prev, ...urls }))
        }
      })
      .catch(() => setAiStatus(null))
      .finally(() => setAiLoading(false))
  }

  useEffect(() => {
    getVariants()
      .then((data) => setVariants(Array.isArray(data) ? data : []))
      .catch(() => {})
    fetchAIStatus()
  }, [])

  const handleApiUrlSave = () => {
    localStorage.setItem('stonebreaker_api_url', apiUrl)
    setIngestStatus({ type: 'success', message: 'API URL saved. Refresh the page for changes to take effect.' })
  }

  const handleIngest = async () => {
    if (!ingestUrl && !ingestVariant) {
      setIngestStatus({ type: 'error', message: 'Provide a URL or select a variant.' })
      return
    }

    setIngesting(true)
    setIngestStatus(null)

    try {
      const data = {}
      if (ingestUrl) data.url = ingestUrl
      if (ingestVariant) data.variant = ingestVariant

      const result = await triggerIngest(data)
      setIngestStatus({
        type: 'success',
        message: result?.message || 'Ingestion triggered successfully.',
      })
      setIngestUrl('')
    } catch (err) {
      setIngestStatus({
        type: 'error',
        message: err.userMessage || 'Ingestion failed.',
      })
    } finally {
      setIngesting(false)
    }
  }

  const handleExport = async () => {
    if (!exportVariant) return
    setLoading(true)
    try {
      const data = await exportDictionary(exportVariant)
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `dictionary-${exportVariant}-${new Date().toISOString().split('T')[0]}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      console.error('Export failed:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleImport = async () => {
    if (!importFile) return
    setImporting(true)
    setImportStatus(null)

    try {
      const text = await importFile.text()
      const data = JSON.parse(text)
      const result = await importDictionary(data)
      setImportStatus({
        type: 'success',
        message: result?.message || `Imported ${result?.count || 'entries'} successfully.`,
      })
      setImportFile(null)
    } catch (err) {
      setImportStatus({
        type: 'error',
        message: err.userMessage || 'Import failed. Check file format.',
      })
    } finally {
      setImporting(false)
    }
  }

  const savePreferences = () => {
    localStorage.setItem('stonebreaker_view_mode', defaultViewMode)
    localStorage.setItem('stonebreaker_sidebar', sidebarDefault ? 'open' : 'closed')
  }

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-100 mb-6">Settings</h1>

      {/* API Configuration */}
      <section className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-6 mb-6">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
          API Configuration
        </h2>
        <div className="space-y-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Backend API URL</label>
            <div className="flex gap-2">
              <input
                type="text"
                value={apiUrl}
                onChange={(e) => setApiUrl(e.target.value)}
                placeholder="/api"
                className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600 font-mono"
              />
              <button
                onClick={handleApiUrlSave}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-sm rounded-lg transition-colors"
              >
                Save
              </button>
            </div>
            <p className="text-xs text-gray-600 mt-1">
              Default: /api (proxied to localhost:8000 in development)
            </p>
          </div>
        </div>
      </section>

      {/* Ingestion Controls */}
      <section className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-6 mb-6">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
          Post Ingestion
        </h2>
        <div className="space-y-3">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Variant (optional)</label>
            <select
              value={ingestVariant}
              onChange={(e) => setIngestVariant(e.target.value)}
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
            >
              <option value="">Select variant...</option>
              {variants.map((v) => (
                <option key={v.name || v.variant_name} value={v.name || v.variant_name}>
                  {v.name || v.variant_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">Post URL (optional)</label>
            <input
              type="text"
              value={ingestUrl}
              onChange={(e) => setIngestUrl(e.target.value)}
              placeholder="https://forgottenlanguages-full.forgottenlanguages.org/..."
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
            />
          </div>
          <button
            onClick={handleIngest}
            disabled={ingesting}
            className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm rounded-lg transition-colors"
          >
            {ingesting ? 'Ingesting...' : 'Trigger Ingestion'}
          </button>
          {ingestStatus && (
            <div
              className={`text-sm p-3 rounded-lg border ${
                ingestStatus.type === 'success'
                  ? 'bg-green-900/20 border-green-700/50 text-green-400'
                  : 'bg-red-900/20 border-red-700/50 text-red-400'
              }`}
            >
              {ingestStatus.message}
            </div>
          )}
        </div>
      </section>

      {/* Import/Export */}
      <section className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-6 mb-6">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
          Dictionary Import / Export
        </h2>

        {/* Export */}
        <div className="mb-6">
          <h3 className="text-xs text-gray-400 font-medium mb-2">Export</h3>
          <div className="flex gap-2">
            <select
              value={exportVariant}
              onChange={(e) => setExportVariant(e.target.value)}
              className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
            >
              <option value="">Select variant to export...</option>
              {variants.map((v) => (
                <option key={v.name || v.variant_name} value={v.name || v.variant_name}>
                  {v.name || v.variant_name}
                </option>
              ))}
            </select>
            <button
              onClick={handleExport}
              disabled={!exportVariant || loading}
              className="px-4 py-2 bg-gray-700 hover:bg-gray-600 disabled:opacity-30 text-gray-300 text-sm rounded-lg transition-colors border border-gray-600"
            >
              {loading ? 'Exporting...' : 'Export JSON'}
            </button>
          </div>
        </div>

        {/* Import */}
        <div>
          <h3 className="text-xs text-gray-400 font-medium mb-2">Import</h3>
          <div className="flex gap-2 items-center">
            <label className="flex-1 cursor-pointer">
              <div className="bg-gray-900 border border-gray-700 border-dashed rounded-lg px-3 py-3 text-sm text-gray-500 text-center hover:bg-gray-800 hover:border-gray-600 transition-colors">
                {importFile ? importFile.name : 'Choose a JSON file to import...'}
              </div>
              <input
                type="file"
                accept=".json"
                onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>
            <button
              onClick={handleImport}
              disabled={!importFile || importing}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 disabled:text-gray-500 text-white text-sm rounded-lg transition-colors"
            >
              {importing ? 'Importing...' : 'Import'}
            </button>
          </div>
          {importStatus && (
            <div
              className={`mt-2 text-sm p-3 rounded-lg border ${
                importStatus.type === 'success'
                  ? 'bg-green-900/20 border-green-700/50 text-green-400'
                  : 'bg-red-900/20 border-red-700/50 text-red-400'
              }`}
            >
              {importStatus.message}
            </div>
          )}
        </div>
      </section>

      {/* AI / LLM Providers */}
      <section className="bg-gray-800/50 rounded-lg border border-indigo-700/30 p-6 mb-6">
        <h2 className="text-sm font-semibold text-indigo-300 uppercase tracking-wider mb-4">
          AI / LLM Providers
        </h2>

        {aiLoading && !aiStatus ? (
          <div className="text-sm text-gray-500">Loading AI status...</div>
        ) : !aiStatus ? (
          <div className="text-sm text-gray-600">
            Could not connect to AI service. Make sure the backend is running.
          </div>
        ) : (
          <>
            {/* Cloud providers */}
            <div className="space-y-4 mb-6">
              {[
                { key: 'anthropic', label: 'Anthropic (Claude)', type: 'key' },
                { key: 'openai', label: 'OpenAI', type: 'key' },
                { key: 'google', label: 'Google (Gemini)', type: 'key' },
              ].map(({ key, label }) => {
                const info = aiStatus?.providers?.[key] || {}
                const testSt = aiTestStatus[key]
                return (
                  <div key={key} className="bg-gray-900/50 rounded-lg border border-gray-700/50 p-4">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <div className={`w-2 h-2 rounded-full ${
                          info.healthy ? 'bg-green-400' : info.enabled ? 'bg-yellow-400' : 'bg-gray-600'
                        }`} />
                        <span className="text-sm font-medium text-gray-200">{label}</span>
                      </div>
                      {info.has_key && (
                        <span className="text-[10px] text-green-500 uppercase tracking-wider">Key set</span>
                      )}
                    </div>
                    <div className="space-y-2">
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">API Key</label>
                        <input
                          type="password"
                          value={aiKeys[key]}
                          onChange={(e) => setAiKeys((p) => ({ ...p, [key]: e.target.value }))}
                          placeholder={info.has_key ? '••••••••  (key set on server)' : 'Enter API key...'}
                          className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-indigo-600 focus:ring-1 focus:ring-indigo-600 font-mono"
                        />
                      </div>
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Model (optional override)</label>
                        <input
                          type="text"
                          value={aiModels[key]}
                          onChange={(e) => setAiModels((p) => ({ ...p, [key]: e.target.value }))}
                          placeholder="e.g. anthropic/claude-sonnet-4-5-20250929"
                          className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-indigo-600 focus:ring-1 focus:ring-indigo-600 font-mono"
                        />
                      </div>
                      <div className="flex gap-2 items-center">
                        <button
                          onClick={async () => {
                            setAiTestStatus((p) => ({ ...p, [key]: 'testing' }))
                            try {
                              const payload = { provider: key }
                              if (aiKeys[key]) payload.api_key = aiKeys[key]
                              if (aiModels[key]) payload.model = aiModels[key]
                              await updateAIProvider(payload)
                              await fetchAIStatus()
                              setAiTestStatus((p) => ({ ...p, [key]: 'success' }))
                            } catch {
                              setAiTestStatus((p) => ({ ...p, [key]: 'error' }))
                            }
                          }}
                          disabled={testSt === 'testing'}
                          className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 disabled:bg-gray-700 text-white text-xs rounded-lg transition-colors"
                        >
                          {testSt === 'testing' ? 'Testing...' : 'Save & Test'}
                        </button>
                        {testSt === 'success' && <span className="text-xs text-green-400">Connected</span>}
                        {testSt === 'error' && <span className="text-xs text-red-400">Failed</span>}
                      </div>
                    </div>
                  </div>
                )
              })}

              {/* Local providers */}
              {[
                { key: 'ollama', label: 'Ollama (Local)' },
                { key: 'vllm', label: 'vLLM' },
                { key: 'lmstudio', label: 'LM Studio' },
              ].map(({ key, label }) => {
                const info = aiStatus?.providers?.[key] || {}
                const testSt = aiTestStatus[key]
                return (
                  <div key={key} className="bg-gray-900/50 rounded-lg border border-gray-700/50 p-4">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <div className={`w-2 h-2 rounded-full ${
                          info.healthy ? 'bg-green-400' : info.enabled ? 'bg-yellow-400' : 'bg-gray-600'
                        }`} />
                        <span className="text-sm font-medium text-gray-200">{label}</span>
                      </div>
                    </div>
                    <div className="space-y-2">
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Base URL</label>
                        <input
                          type="text"
                          value={aiUrls[key]}
                          onChange={(e) => setAiUrls((p) => ({ ...p, [key]: e.target.value }))}
                          placeholder={key === 'ollama' ? 'http://localhost:11434' : 'http://localhost:8080'}
                          className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-indigo-600 focus:ring-1 focus:ring-indigo-600 font-mono"
                        />
                      </div>
                      <div>
                        <label className="block text-xs text-gray-500 mb-1">Model</label>
                        <input
                          type="text"
                          value={aiModels[key]}
                          onChange={(e) => setAiModels((p) => ({ ...p, [key]: e.target.value }))}
                          placeholder={key === 'ollama' ? 'ollama_chat/llama3' : 'openai/default'}
                          className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-indigo-600 focus:ring-1 focus:ring-indigo-600 font-mono"
                        />
                      </div>
                      <div className="flex gap-2 items-center">
                        <button
                          onClick={async () => {
                            setAiTestStatus((p) => ({ ...p, [key]: 'testing' }))
                            try {
                              const payload = { provider: key }
                              if (aiUrls[key]) payload.base_url = aiUrls[key]
                              if (aiModels[key]) payload.model = aiModels[key]
                              await updateAIProvider(payload)
                              await fetchAIStatus()
                              setAiTestStatus((p) => ({ ...p, [key]: 'success' }))
                            } catch {
                              setAiTestStatus((p) => ({ ...p, [key]: 'error' }))
                            }
                          }}
                          disabled={testSt === 'testing'}
                          className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 disabled:bg-gray-700 text-white text-xs rounded-lg transition-colors"
                        >
                          {testSt === 'testing' ? 'Testing...' : 'Save & Test'}
                        </button>
                        {testSt === 'success' && <span className="text-xs text-green-400">Connected</span>}
                        {testSt === 'error' && <span className="text-xs text-red-400">Failed</span>}
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>

            {/* Role assignments */}
            <div>
              <h3 className="text-xs text-gray-400 font-medium mb-3 uppercase tracking-wider">
                Role Assignments
              </h3>
              <div className="grid grid-cols-2 gap-3">
                {[
                  { role: 'translation', label: 'Translation' },
                  { role: 'token_classify', label: 'Token Classify' },
                  { role: 'pattern_analysis', label: 'Pattern Analysis' },
                  { role: 'approximation', label: 'Approximation' },
                ].map(({ role, label }) => {
                  const roleInfo = aiStatus?.roles?.[role] || {}
                  return (
                    <div key={role}>
                      <label className="block text-xs text-gray-500 mb-1">{label}</label>
                      <div className="flex items-center gap-2">
                        <select
                          value={roleInfo.provider || ''}
                          onChange={async (e) => {
                            try {
                              await updateAIRole({ role, provider: e.target.value })
                              fetchAIStatus()
                            } catch { /* ignore */ }
                          }}
                          className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-indigo-600"
                        >
                          <option value="">None</option>
                          {Object.entries(aiStatus?.providers || {})
                            .filter(([, info]) => info.enabled)
                            .map(([name]) => (
                              <option key={name} value={name}>{name}</option>
                            ))}
                        </select>
                        <div className={`w-2 h-2 rounded-full shrink-0 ${
                          roleInfo.available ? 'bg-green-400' : 'bg-gray-600'
                        }`} />
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          </>
        )}
      </section>

      {/* Display Preferences */}
      <section className="bg-gray-800/50 rounded-lg border border-gray-700/50 p-6">
        <h2 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
          Display Preferences
        </h2>
        <div className="space-y-4">
          <div>
            <label className="block text-xs text-gray-500 mb-1">Default view mode (Decoder Workbench)</label>
            <select
              value={defaultViewMode}
              onChange={(e) => setDefaultViewMode(e.target.value)}
              className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-emerald-600"
            >
              <option value="Raw">Raw</option>
              <option value="Decoded">Decoded</option>
              <option value="Side-by-Side">Side-by-Side</option>
              <option value="Approximation">Approximation</option>
            </select>
          </div>
          <div>
            <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer">
              <input
                type="checkbox"
                checked={sidebarDefault}
                onChange={(e) => setSidebarDefault(e.target.checked)}
                className="accent-emerald-500"
              />
              Show right sidebar by default in Decoder Workbench
            </label>
          </div>
          <button
            onClick={savePreferences}
            className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-sm rounded-lg transition-colors"
          >
            Save Preferences
          </button>
        </div>
      </section>

      {/* About */}
      <div className="mt-8 text-center text-xs text-gray-600">
        <div className="font-semibold text-gray-500 tracking-wider mb-1">STONEBREAKER</div>
        <div>Forgotten Languages Decoder Tool</div>
        <div className="mt-1">
          Built for systematic decoding of constructed languages from the Forgotten Languages blog.
        </div>
      </div>
    </div>
  )
}
