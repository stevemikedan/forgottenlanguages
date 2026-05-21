import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { getTokenContexts, getDictionary, createDictEntry, type TokenContext, type DictEntry } from '../api';

export default function TokenContextView() {
  const { token } = useParams<{ token: string }>();
  const [contexts, setContexts] = useState<TokenContext[]>([]);
  const [dictEntries, setDictEntries] = useState<DictEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [english, setEnglish] = useState('');
  const [confidence, setConfidence] = useState(0.5);
  const [signal, setSignal] = useState('context');
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!token) return;
    setLoading(true);
    Promise.all([
      getTokenContexts(token, 200),
      getDictionary({ search: token, limit: 10 }),
    ]).then(([ctx, dict]) => {
      setContexts(ctx);
      setDictEntries(dict);
      if (dict.length > 0) {
        setEnglish(dict[0].english);
        setConfidence(dict[0].confidence);
        setSignal(dict[0].signal);
      }
    }).catch(() => {}).finally(() => setLoading(false));
  }, [token]);

  const handleSave = async () => {
    if (!token || !english.trim()) return;
    await createDictEntry({ conlang: token, english: english.trim(), confidence, signal });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
    // Refresh dict entries
    getDictionary({ search: token, limit: 10 }).then(setDictEntries).catch(() => {});
  };

  if (!token) return null;

  return (
    <div>
      <Link to="/dictionary/frequency" className="text-sm text-gray-500 hover:text-gray-300">&larr; Back to frequency</Link>
      <div className="flex items-start justify-between mt-2 mb-6">
        <div>
          <h2 className="text-2xl font-bold text-purple-300 font-mono">{decodeURIComponent(token)}</h2>
          <p className="text-sm text-gray-500 mt-1">{contexts.length} occurrences across the corpus</p>
        </div>
      </div>

      {/* Mapping Form */}
      <div className="bg-gray-900 border border-gray-800 rounded-lg p-4 mb-6">
        <h3 className="text-xs text-gray-500 uppercase mb-3">Add / Update Mapping</h3>
        <div className="flex gap-3">
          <input
            type="text"
            value={english}
            onChange={e => setEnglish(e.target.value)}
            placeholder="English translation..."
            className="flex-1 px-3 py-2 bg-gray-800 border border-gray-700 rounded text-sm text-gray-100"
          />
          <input
            type="number"
            min="0.1"
            max="1.0"
            step="0.05"
            value={confidence}
            onChange={e => setConfidence(Number(e.target.value))}
            className="w-20 px-2 py-2 bg-gray-800 border border-gray-700 rounded text-sm text-gray-100"
          />
          <select
            value={signal}
            onChange={e => setSignal(e.target.value)}
            className="px-2 py-2 bg-gray-800 border border-gray-700 rounded text-sm text-gray-100"
          >
            <option value="function">function</option>
            <option value="grammar">grammar</option>
            <option value="context">context</option>
            <option value="domain">domain</option>
            <option value="pattern">pattern</option>
            <option value="stone">stone</option>
          </select>
          <button
            onClick={handleSave}
            disabled={!english.trim()}
            className="px-4 py-2 bg-amber-600 hover:bg-amber-500 disabled:bg-gray-700 text-white rounded text-sm"
          >
            {saved ? 'Saved!' : 'Save'}
          </button>
        </div>

        {dictEntries.length > 0 && (
          <div className="mt-3 flex gap-2 flex-wrap">
            {dictEntries.map(e => (
              <span key={e.id} className="px-2 py-1 bg-gray-800 rounded text-xs text-gray-300">
                {e.conlang} &rarr; <span className="text-green-300">{e.english}</span>
                <span className="text-gray-500 ml-1">({(e.confidence * 100).toFixed(0)}%)</span>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Contexts */}
      {loading ? (
        <p className="text-gray-500">Loading contexts...</p>
      ) : (
        <div className="space-y-2">
          {contexts.map((ctx, i) => (
            <div key={i} className="bg-gray-900 border border-gray-800 rounded p-3">
              <p className="text-xs text-gray-500 mb-1">
                <Link to={`/posts/${ctx.post_id}`} className="text-blue-400 hover:text-blue-300">
                  {ctx.post_title || `Post #${ctx.post_id}`}
                </Link>
                <span className="ml-2">position {ctx.position}</span>
              </p>
              <p className="text-sm text-gray-300 font-mono">
                {highlightToken(ctx.context, decodeURIComponent(token))}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function highlightToken(context: string, token: string): React.ReactNode {
  const parts = context.split(new RegExp(`(${escapeRegex(token)})`, 'gi'));
  return parts.map((part, i) =>
    part.toLowerCase() === token.toLowerCase()
      ? <span key={i} className="text-amber-300 font-bold bg-amber-900/30 px-0.5 rounded">{part}</span>
      : <span key={i}>{part}</span>
  );
}

function escapeRegex(str: string) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
