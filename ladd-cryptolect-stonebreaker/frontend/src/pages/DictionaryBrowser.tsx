import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getDictionary, deleteDictEntry, importDictionary, type DictEntry } from '../api';

const SIGNALS = ['', 'function', 'grammar', 'context', 'domain', 'pattern', 'stone'];

export default function DictionaryBrowser() {
  const [entries, setEntries] = useState<DictEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [signalFilter, setSignalFilter] = useState('');
  const [minConf, setMinConf] = useState(0);
  const [showImport, setShowImport] = useState(false);
  const [importText, setImportText] = useState('');
  const [importMsg, setImportMsg] = useState('');

  const load = () => {
    setLoading(true);
    getDictionary({
      search: search || undefined,
      signal: signalFilter || undefined,
      min_confidence: minConf || undefined,
      limit: 500,
    }).then(setEntries).catch(() => {}).finally(() => setLoading(false));
  };

  useEffect(load, [search, signalFilter, minConf]);

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this dictionary entry?')) return;
    await deleteDictEntry(id);
    load();
  };

  const handleImport = async () => {
    try {
      const data = JSON.parse(importText);
      const payload = Array.isArray(data)
        ? { variant: 'ladd', entries: data }
        : data;
      const res = await importDictionary(payload);
      setImportMsg(`Imported: ${res.imported}, Updated: ${res.updated}`);
      setImportText('');
      load();
    } catch (e: any) {
      setImportMsg(`Error: ${e.message}`);
    }
  };

  const confColor = (c: number) => {
    if (c >= 0.85) return 'text-green-400';
    if (c >= 0.60) return 'text-yellow-400';
    if (c >= 0.40) return 'text-orange-400';
    return 'text-red-400';
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-amber-400">Dictionary ({entries.length})</h2>
        <div className="flex gap-2">
          <a
            href="/api/dictionary/export?format=json"
            className="px-3 py-1.5 bg-gray-800 border border-gray-700 rounded text-xs text-gray-300 hover:bg-gray-700"
          >
            Export JSON
          </a>
          <a
            href="/api/dictionary/export?format=csv"
            className="px-3 py-1.5 bg-gray-800 border border-gray-700 rounded text-xs text-gray-300 hover:bg-gray-700"
          >
            Export CSV
          </a>
          <button
            onClick={() => setShowImport(!showImport)}
            className="px-3 py-1.5 bg-amber-700 hover:bg-amber-600 rounded text-xs text-white"
          >
            Import
          </button>
        </div>
      </div>

      {/* Import Panel */}
      {showImport && (
        <div className="mb-4 bg-gray-900 border border-gray-800 rounded-lg p-4">
          <textarea
            value={importText}
            onChange={e => setImportText(e.target.value)}
            placeholder='Paste JSON array: [{"conlang":"fw","english":"the","confidence":0.95,"signal":"function"},...]'
            className="w-full h-32 bg-gray-800 border border-gray-700 rounded p-2 text-sm text-gray-100 font-mono"
          />
          <div className="flex items-center gap-3 mt-2">
            <button
              onClick={handleImport}
              disabled={!importText.trim()}
              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-500 disabled:bg-gray-700 rounded text-xs text-white"
            >
              Import
            </button>
            {importMsg && <span className="text-xs text-gray-400">{importMsg}</span>}
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="flex gap-3 mb-4">
        <input
          type="text"
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="Search conlang or english..."
          className="flex-1 px-3 py-2 bg-gray-900 border border-gray-800 rounded text-sm text-gray-100"
        />
        <select
          value={signalFilter}
          onChange={e => setSignalFilter(e.target.value)}
          className="px-3 py-2 bg-gray-900 border border-gray-800 rounded text-sm text-gray-100"
        >
          {SIGNALS.map(s => (
            <option key={s} value={s}>{s || 'All signals'}</option>
          ))}
        </select>
        <select
          value={minConf}
          onChange={e => setMinConf(Number(e.target.value))}
          className="px-3 py-2 bg-gray-900 border border-gray-800 rounded text-sm text-gray-100"
        >
          <option value={0}>All confidence</option>
          <option value={0.4}>&ge;40%</option>
          <option value={0.6}>&ge;60%</option>
          <option value={0.85}>&ge;85%</option>
        </select>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-gray-500 uppercase border-b border-gray-800">
              <th className="pb-2 pr-4">Conlang</th>
              <th className="pb-2 pr-4">English</th>
              <th className="pb-2 pr-4">Confidence</th>
              <th className="pb-2 pr-4">Signal</th>
              <th className="pb-2 pr-4">Notes</th>
              <th className="pb-2"></th>
            </tr>
          </thead>
          <tbody>
            {entries.map(e => (
              <tr key={e.id} className="border-b border-gray-800/50 hover:bg-gray-900/50">
                <td className="py-2 pr-4">
                  <Link
                    to={`/tokens/${encodeURIComponent(e.conlang)}`}
                    className="font-mono text-purple-300 hover:text-purple-200"
                  >
                    {e.conlang}
                  </Link>
                </td>
                <td className="py-2 pr-4 text-green-300">{e.english}</td>
                <td className={`py-2 pr-4 font-mono ${confColor(e.confidence)}`}>
                  {(e.confidence * 100).toFixed(0)}%
                </td>
                <td className="py-2 pr-4">
                  <span className="px-1.5 py-0.5 bg-gray-800 rounded text-xs text-gray-400">
                    {e.signal}
                  </span>
                </td>
                <td className="py-2 pr-4 text-gray-500 text-xs max-w-48 truncate">{e.notes || '—'}</td>
                <td className="py-2">
                  <button
                    onClick={() => handleDelete(e.id)}
                    className="text-xs text-red-600 hover:text-red-400"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
