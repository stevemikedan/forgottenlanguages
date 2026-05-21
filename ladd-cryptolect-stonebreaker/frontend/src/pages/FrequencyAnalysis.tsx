import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getTokenFrequency, type TokenFrequency } from '../api';

export default function FrequencyAnalysis() {
  const [tokens, setTokens] = useState<TokenFrequency[]>([]);
  const [loading, setLoading] = useState(true);
  const [limit, setLimit] = useState(100);
  const [showUnmapped, setShowUnmapped] = useState(false);

  useEffect(() => {
    setLoading(true);
    getTokenFrequency({ limit })
      .then(setTokens)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [limit]);

  const displayed = showUnmapped ? tokens.filter(t => !t.mapped) : tokens;
  const maxCount = displayed[0]?.count || 1;

  return (
    <div>
      <h2 className="text-2xl font-bold text-amber-400 mb-2">Frequency Analysis</h2>
      <p className="text-sm text-gray-500 mb-6">
        Token frequency across the Ladd corpus. Zipf's law predicts the most frequent tokens are function words.
      </p>

      <div className="flex gap-3 mb-4">
        <select
          value={limit}
          onChange={e => setLimit(Number(e.target.value))}
          className="px-3 py-2 bg-gray-900 border border-gray-800 rounded text-sm text-gray-100"
        >
          <option value={50}>Top 50</option>
          <option value={100}>Top 100</option>
          <option value={200}>Top 200</option>
          <option value={500}>Top 500</option>
        </select>
        <label className="flex items-center gap-2 text-sm text-gray-400">
          <input
            type="checkbox"
            checked={showUnmapped}
            onChange={e => setShowUnmapped(e.target.checked)}
            className="rounded"
          />
          Unmapped only
        </label>
      </div>

      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <div className="space-y-1">
          {displayed.map((t, i) => (
            <div key={t.token} className="flex items-center gap-3 group">
              <span className="text-xs text-gray-600 w-6 text-right">{i + 1}</span>
              <Link
                to={`/tokens/${encodeURIComponent(t.token)}`}
                className={`font-mono text-sm w-28 truncate ${t.mapped ? 'text-green-300' : 'text-purple-300'} hover:underline`}
              >
                {t.token}
              </Link>
              <div className="flex-1 h-4 bg-gray-900 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${t.mapped ? 'bg-green-800/60' : 'bg-purple-800/60'}`}
                  style={{ width: `${(t.count / maxCount) * 100}%` }}
                />
              </div>
              <span className="text-xs text-gray-500 w-12 text-right">{t.count}</span>
              {t.mapped && (
                <span className="text-xs text-green-500 w-24 truncate">{t.english}</span>
              )}
              {!t.mapped && (
                <span className="text-xs text-gray-600 w-24">unmapped</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
