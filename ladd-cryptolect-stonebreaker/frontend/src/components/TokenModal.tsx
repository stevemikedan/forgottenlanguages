import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getTokenContexts, getDictionary, type DecodedToken, type TokenContext, type DictEntry } from '../api';

interface TokenModalProps {
  token: DecodedToken;
  onClose: () => void;
  onSave: (conlang: string, english: string, confidence: number, signal: string) => void;
}

export default function TokenModal({ token, onClose, onSave }: TokenModalProps) {
  const [english, setEnglish] = useState(token.decoded || '');
  const [confidence, setConfidence] = useState(token.confidence || 0.5);
  const [signal, setSignal] = useState(token.signal || 'context');
  const [contexts, setContexts] = useState<TokenContext[]>([]);
  const [existing, setExisting] = useState<DictEntry[]>([]);
  const [showContexts, setShowContexts] = useState(false);

  useEffect(() => {
    getTokenContexts(token.original, 20).then(setContexts).catch(() => {});
    getDictionary({ search: token.original, limit: 10 }).then(setExisting).catch(() => {});
  }, [token.original]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!english.trim()) return;
    onSave(token.original, english.trim(), confidence, signal);
  };

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-gray-900 border border-gray-700 rounded-lg w-full max-w-lg max-h-[80vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
        <div className="p-4 border-b border-gray-800 flex items-center justify-between">
          <div>
            <h3 className="font-bold text-purple-300 font-mono text-lg">{token.original}</h3>
            {token.mapped && (
              <p className="text-sm text-gray-400 mt-0.5">
                Current mapping: <span className="text-green-400">{token.decoded}</span>
                <span className="text-gray-500 ml-1">({(token.confidence * 100).toFixed(0)}%)</span>
              </p>
            )}
          </div>
          <button onClick={onClose} className="text-gray-500 hover:text-gray-300 text-xl">&times;</button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-3 border-b border-gray-800">
          <div>
            <label className="text-xs text-gray-500 uppercase">English Mapping</label>
            <input
              type="text"
              value={english}
              onChange={e => setEnglish(e.target.value)}
              className="w-full mt-1 px-3 py-2 bg-gray-800 border border-gray-700 rounded text-sm text-gray-100 focus:outline-none focus:border-amber-500"
              placeholder="English translation..."
              autoFocus
            />
          </div>

          <div className="flex gap-3">
            <div className="flex-1">
              <label className="text-xs text-gray-500 uppercase">Confidence</label>
              <input
                type="range"
                min="0.1"
                max="1.0"
                step="0.05"
                value={confidence}
                onChange={e => setConfidence(Number(e.target.value))}
                className="w-full mt-1"
              />
              <p className="text-xs text-gray-500 text-center">{(confidence * 100).toFixed(0)}%</p>
            </div>
            <div className="flex-1">
              <label className="text-xs text-gray-500 uppercase">Signal</label>
              <select
                value={signal}
                onChange={e => setSignal(e.target.value)}
                className="w-full mt-1 px-2 py-2 bg-gray-800 border border-gray-700 rounded text-sm text-gray-100"
              >
                <option value="function">Function word</option>
                <option value="grammar">Grammar</option>
                <option value="context">Context</option>
                <option value="domain">Domain</option>
                <option value="pattern">Pattern</option>
                <option value="stone">Stone (confirmed)</option>
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={!english.trim()}
            className="w-full py-2 bg-amber-600 hover:bg-amber-500 disabled:bg-gray-700 text-white rounded text-sm font-medium transition"
          >
            Save Mapping
          </button>
        </form>

        {/* Existing entries for this token */}
        {existing.length > 0 && (
          <div className="p-4 border-b border-gray-800">
            <h4 className="text-xs text-gray-500 uppercase mb-2">Existing Dictionary Entries</h4>
            {existing.map(e => (
              <div key={e.id} className="flex items-center justify-between py-1">
                <span className="text-sm text-gray-300">
                  <span className="font-mono text-purple-300">{e.conlang}</span>
                  <span className="mx-2 text-gray-600">&rarr;</span>
                  <span className="text-green-300">{e.english}</span>
                </span>
                <span className="text-xs text-gray-500">{(e.confidence * 100).toFixed(0)}% {e.signal}</span>
              </div>
            ))}
          </div>
        )}

        {/* Cross-post contexts */}
        <div className="p-4">
          <button
            onClick={() => setShowContexts(!showContexts)}
            className="text-xs text-gray-500 hover:text-gray-300 uppercase mb-2"
          >
            {showContexts ? 'Hide' : 'Show'} Cross-post Contexts ({contexts.length})
          </button>

          {showContexts && (
            <div className="space-y-2 mt-2">
              {contexts.map((ctx, i) => (
                <div key={i} className="bg-gray-800/50 rounded p-2">
                  <p className="text-xs text-gray-500 mb-1">
                    <Link to={`/posts/${ctx.post_id}`} className="text-blue-400 hover:text-blue-300">
                      {ctx.post_title || `Post #${ctx.post_id}`}
                    </Link>
                  </p>
                  <p className="text-sm text-gray-300 font-mono">
                    {highlightToken(ctx.context, token.original)}
                  </p>
                </div>
              ))}
              {contexts.length > 0 && (
                <Link
                  to={`/tokens/${encodeURIComponent(token.original)}`}
                  className="text-xs text-amber-400 hover:text-amber-300"
                >
                  View all contexts &rarr;
                </Link>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function highlightToken(context: string, token: string): React.ReactNode {
  const parts = context.split(new RegExp(`(${escapeRegex(token)})`, 'gi'));
  return parts.map((part, i) =>
    part.toLowerCase() === token.toLowerCase()
      ? <span key={i} className="text-amber-300 font-bold">{part}</span>
      : <span key={i}>{part}</span>
  );
}

function escapeRegex(str: string) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}
