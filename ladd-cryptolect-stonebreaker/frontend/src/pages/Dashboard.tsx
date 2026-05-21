import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getTokenStats, getDictionary, getPosts, getUnmappedTokens, ingestPosts, type TokenFrequency } from '../api';

export default function Dashboard() {
  const [stats, setStats] = useState<any>(null);
  const [dictSize, setDictSize] = useState(0);
  const [postCount, setPostCount] = useState(0);
  const [unmapped, setUnmapped] = useState<TokenFrequency[]>([]);
  const [ingesting, setIngesting] = useState(false);
  const [msg, setMsg] = useState('');

  useEffect(() => {
    getTokenStats().then(setStats).catch(() => {});
    getDictionary({ limit: 1 }).then((d) => setDictSize(d.length > 0 ? -1 : 0)).catch(() => {});
    getDictionary().then((d) => setDictSize(d.length)).catch(() => {});
    getPosts().then((p) => setPostCount(p.length)).catch(() => {});
    getUnmappedTokens({ limit: 20 }).then(setUnmapped).catch(() => {});
  }, []);

  const handleIngest = async () => {
    setIngesting(true);
    try {
      const res = await ingestPosts();
      setMsg(res.message);
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    }
    setIngesting(false);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h2 className="text-2xl font-bold text-amber-400">Dashboard</h2>
          <p className="text-sm text-gray-500 mt-1">Ladd Cryptolect Decoder — Corpus Overview</p>
        </div>
        <button
          onClick={handleIngest}
          disabled={ingesting}
          className="px-4 py-2 bg-amber-600 hover:bg-amber-500 disabled:bg-gray-700 text-white rounded text-sm font-medium transition"
        >
          {ingesting ? 'Ingesting...' : 'Ingest Posts from FL'}
        </button>
      </div>

      {msg && (
        <div className="mb-4 px-4 py-2 bg-gray-800 border border-gray-700 rounded text-sm text-gray-300">
          {msg}
        </div>
      )}

      {/* Stats Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <StatCard label="Posts Ingested" value={postCount} />
        <StatCard label="Dictionary Entries" value={dictSize} />
        <StatCard label="Unique Tokens" value={stats?.unique_tokens ?? '—'} />
        <StatCard label="Mapped Tokens" value={stats?.mapped_tokens ?? '—'} />
        <StatCard label="Unmapped Tokens" value={stats?.unmapped_tokens ?? '—'} />
        <StatCard label="Total Occurrences" value={stats?.total_occurrences ?? '—'} />
        <StatCard
          label="Coverage"
          value={stats?.coverage != null ? `${(stats.coverage * 100).toFixed(1)}%` : '—'}
        />
      </div>

      {/* Unmapped Tokens Alert */}
      {unmapped.length > 0 && (
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-amber-400 mb-3">
            Top Unmapped Tokens (high frequency, not yet in dictionary)
          </h3>
          <div className="flex flex-wrap gap-2">
            {unmapped.map((t) => (
              <Link
                key={t.token}
                to={`/tokens/${encodeURIComponent(t.token)}`}
                className="px-3 py-1 bg-purple-900/40 border border-purple-700/50 rounded text-sm text-purple-300 hover:bg-purple-800/50 transition"
              >
                <span className="font-mono">{t.token}</span>
                <span className="ml-2 text-gray-500">x{t.count}</span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
      <p className="text-xs text-gray-500 uppercase tracking-wider">{label}</p>
      <p className="text-2xl font-bold text-gray-100 mt-1">{value}</p>
    </div>
  );
}
