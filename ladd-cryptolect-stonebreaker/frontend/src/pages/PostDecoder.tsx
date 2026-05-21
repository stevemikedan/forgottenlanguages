import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  getDecodedPost, createDictEntry, gapFillDecode, stoneMatch, acceptMapping,
  type DecodedPost, type DecodedToken, type DecodedSection, type GapFillResult, type ProposedMapping, type StoneCandidate,
} from '../api';
import TokenModal from '../components/TokenModal';

export default function PostDecoder() {
  const { id } = useParams<{ id: string }>();
  const [post, setPost] = useState<DecodedPost | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedToken, setSelectedToken] = useState<DecodedToken | null>(null);
  const [showRaw, setShowRaw] = useState<Record<number, boolean>>({});

  // LLM state
  const [llmResults, setLlmResults] = useState<Record<number, GapFillResult>>({});
  const [llmLoading, setLlmLoading] = useState<Record<number, boolean>>({});
  const [llmAllLoading, setLlmAllLoading] = useState(false);
  const [stoneResults, setStoneResults] = useState<{ topic_analysis: string; candidates: StoneCandidate[] } | null>(null);
  const [stoneLoading, setStoneLoading] = useState(false);

  const loadPost = () => {
    if (!id) return;
    setLoading(true);
    getDecodedPost(Number(id))
      .then(setPost)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(loadPost, [id]);

  const handleSaveMapping = async (conlang: string, english: string, confidence: number, signal: string) => {
    await createDictEntry({ conlang, english, confidence, signal });
    setSelectedToken(null);
    loadPost();
  };

  const handleGapFill = async (sectionId: number) => {
    if (!id) return;
    setLlmLoading(prev => ({ ...prev, [sectionId]: true }));
    try {
      const res = await gapFillDecode(Number(id), sectionId);
      for (const r of res.results) {
        setLlmResults(prev => ({ ...prev, [r.section_id]: r }));
      }
    } catch (e: any) {
      setLlmResults(prev => ({ ...prev, [sectionId]: { section_id: sectionId, status: 'error', error: e.message, proposed_mappings: [] } }));
    }
    setLlmLoading(prev => ({ ...prev, [sectionId]: false }));
  };

  const handleGapFillAll = async () => {
    if (!id) return;
    setLlmAllLoading(true);
    try {
      const res = await gapFillDecode(Number(id));
      for (const r of res.results) {
        setLlmResults(prev => ({ ...prev, [r.section_id]: r }));
      }
    } catch (e: any) {
      console.error(e);
    }
    setLlmAllLoading(false);
  };

  const handleStoneMatch = async () => {
    if (!id) return;
    setStoneLoading(true);
    try {
      const res = await stoneMatch(Number(id));
      setStoneResults({ topic_analysis: res.topic_analysis, candidates: res.candidates });
    } catch (e: any) {
      setStoneResults({ topic_analysis: `Error: ${e.message}`, candidates: [] });
    }
    setStoneLoading(false);
  };

  const handleAcceptMapping = async (m: ProposedMapping) => {
    await acceptMapping({ conlang: m.conlang, english: m.english, confidence: m.confidence, signal: 'context', notes: `LLM: ${m.reasoning}` });
    loadPost();
  };

  const handleAcceptAll = async (mappings: ProposedMapping[]) => {
    for (const m of mappings) {
      if (m.confidence >= 0.4) {
        await acceptMapping({ conlang: m.conlang, english: m.english, confidence: m.confidence, signal: 'context', notes: `LLM: ${m.reasoning}` });
      }
    }
    loadPost();
  };

  if (loading) return <p className="text-gray-500">Loading post...</p>;
  if (!post) return <p className="text-red-400">Post not found.</p>;

  return (
    <div>
      {/* Header */}
      <div className="mb-4">
        <Link to="/posts" className="text-sm text-gray-500 hover:text-gray-300">&larr; Back to posts</Link>
        <h2 className="text-xl font-bold text-amber-400 mt-2">{post.title || 'Untitled'}</h2>
        <p className="text-xs text-gray-500 mt-1">
          {post.date || 'No date'} &middot;{' '}
          <a href={post.url} target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:text-blue-300">
            View on FL
          </a>
        </p>
      </div>

      {/* LLM Controls */}
      <div className="bg-gray-900 border border-gray-800 rounded-lg p-3 mb-4 flex items-center gap-3 flex-wrap">
        <span className="text-xs text-gray-500 uppercase font-semibold">AI Decode:</span>
        <button
          onClick={handleGapFillAll}
          disabled={llmAllLoading}
          className="px-3 py-1.5 bg-indigo-700 hover:bg-indigo-600 disabled:bg-gray-700 text-white rounded text-xs font-medium transition"
        >
          {llmAllLoading ? 'Decoding all sections...' : 'Gap-Fill All Sections'}
        </button>
        <button
          onClick={handleStoneMatch}
          disabled={stoneLoading}
          className="px-3 py-1.5 bg-purple-700 hover:bg-purple-600 disabled:bg-gray-700 text-white rounded text-xs font-medium transition"
        >
          {stoneLoading ? 'Searching...' : 'Find Source Text (Stone)'}
        </button>
      </div>

      {/* Stone Match Results */}
      {stoneResults && (
        <div className="bg-purple-950/30 border border-purple-800/40 rounded-lg p-4 mb-4">
          <h3 className="text-sm font-semibold text-purple-300 mb-2">Stone Match Analysis</h3>
          <p className="text-sm text-gray-300 mb-3">{stoneResults.topic_analysis}</p>
          {stoneResults.candidates.length > 0 ? (
            <div className="space-y-2">
              {stoneResults.candidates.map((c, i) => (
                <div key={i} className="bg-gray-900/50 rounded p-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <p className="text-sm font-medium text-gray-200">{c.title}</p>
                      <p className="text-xs text-gray-500">{c.author}{c.year ? ` (${c.year})` : ''}</p>
                    </div>
                    <span className={`text-xs px-2 py-0.5 rounded ${c.confidence >= 0.6 ? 'bg-green-900/40 text-green-300' : 'bg-yellow-900/40 text-yellow-300'}`}>
                      {(c.confidence * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 mt-1">{c.reasoning}</p>
                  {c.search_query && (
                    <a
                      href={`https://scholar.google.com/scholar?q=${encodeURIComponent(c.search_query)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-blue-400 hover:text-blue-300 mt-1 inline-block"
                    >
                      Search Google Scholar &rarr;
                    </a>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-gray-500">No strong candidates identified.</p>
          )}
        </div>
      )}

      {/* Sections */}
      <div className="space-y-4">
        {post.sections.map((section) => {
          if (section.section_type === 'image') return null;

          if (section.section_type === 'english' || section.section_type === 'bibliography') {
            return (
              <div key={section.id} className="px-4 py-3 bg-amber-950/20 border-l-2 border-amber-600/50 rounded-r">
                <p className="text-sm text-amber-200/80 whitespace-pre-wrap">{section.raw_text}</p>
                <span className="text-[10px] text-amber-700 uppercase mt-1 inline-block">{section.section_type}</span>
              </div>
            );
          }

          if (section.section_type === 'conlang') {
            return (
              <ConlangSection
                key={section.id}
                section={section}
                showRaw={showRaw[section.id] || false}
                onToggleRaw={() => setShowRaw({ ...showRaw, [section.id]: !showRaw[section.id] })}
                onTokenClick={setSelectedToken}
                onGapFill={() => handleGapFill(section.id)}
                llmResult={llmResults[section.id]}
                llmLoading={llmLoading[section.id] || false}
                onAcceptMapping={handleAcceptMapping}
                onAcceptAll={handleAcceptAll}
              />
            );
          }

          return (
            <div key={section.id} className="px-4 py-2 bg-gray-900/50 rounded">
              <p className="text-sm text-gray-400 whitespace-pre-wrap">{section.raw_text}</p>
              <span className="text-[10px] text-gray-600 uppercase">{section.section_type}</span>
            </div>
          );
        })}
      </div>

      {selectedToken && (
        <TokenModal
          token={selectedToken}
          onClose={() => setSelectedToken(null)}
          onSave={handleSaveMapping}
        />
      )}
    </div>
  );
}


function ConlangSection({
  section, showRaw, onToggleRaw, onTokenClick, onGapFill,
  llmResult, llmLoading, onAcceptMapping, onAcceptAll,
}: {
  section: DecodedSection;
  showRaw: boolean;
  onToggleRaw: () => void;
  onTokenClick: (t: DecodedToken) => void;
  onGapFill: () => void;
  llmResult?: GapFillResult;
  llmLoading: boolean;
  onAcceptMapping: (m: ProposedMapping) => void;
  onAcceptAll: (m: ProposedMapping[]) => void;
}) {
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-3">
          <span className="text-[10px] text-purple-400 uppercase font-semibold">Conlang</span>
          {section.mapped_ratio != null && (
            <span className="text-[10px] text-gray-500">
              {(section.mapped_ratio * 100).toFixed(0)}% mapped &middot; conf {(section.confidence * 100).toFixed(0)}%
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={onGapFill}
            disabled={llmLoading}
            className="text-[10px] px-2 py-0.5 bg-indigo-800/50 hover:bg-indigo-700/50 disabled:bg-gray-800 text-indigo-300 rounded transition"
          >
            {llmLoading ? 'Decoding...' : 'AI Gap-Fill'}
          </button>
          <button
            onClick={onToggleRaw}
            className="text-[10px] text-gray-500 hover:text-gray-300"
          >
            {showRaw ? 'Show decoded' : 'Show raw'}
          </button>
        </div>
      </div>

      {/* Token display */}
      {showRaw ? (
        <p className="text-sm text-purple-300 font-mono whitespace-pre-wrap">{section.raw_text}</p>
      ) : (
        <div className="flex flex-wrap gap-1">
          {section.tokens.map((tok, i) => (
            <TokenChip key={i} token={tok} onClick={() => onTokenClick(tok)} />
          ))}
        </div>
      )}

      {/* LLM Result */}
      {llmResult && llmResult.status === 'decoded' && (
        <div className="mt-3 border-t border-gray-800 pt-3">
          {/* Full translation */}
          {llmResult.full_translation && (
            <div className="mb-3">
              <span className="text-[10px] text-indigo-400 uppercase font-semibold">AI Translation</span>
              <p className="text-sm text-gray-300 mt-1 bg-indigo-950/20 border border-indigo-900/30 rounded p-2">
                {llmResult.full_translation}
              </p>
            </div>
          )}

          {/* Proposed mappings */}
          {llmResult.proposed_mappings.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] text-indigo-400 uppercase font-semibold">
                  Proposed Mappings ({llmResult.proposed_mappings.length})
                </span>
                <button
                  onClick={() => onAcceptAll(llmResult.proposed_mappings)}
                  className="text-[10px] px-2 py-0.5 bg-green-800/40 hover:bg-green-700/40 text-green-300 rounded transition"
                >
                  Accept All (&ge;40%)
                </button>
              </div>
              <div className="space-y-1">
                {llmResult.proposed_mappings.map((m, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs">
                    <span className="font-mono text-purple-300 w-24 truncate">{m.conlang}</span>
                    <span className="text-gray-600">&rarr;</span>
                    <span className="text-green-300 w-24 truncate">{m.english}</span>
                    <span className={`w-10 text-right ${m.confidence >= 0.6 ? 'text-green-500' : m.confidence >= 0.4 ? 'text-yellow-500' : 'text-orange-500'}`}>
                      {(m.confidence * 100).toFixed(0)}%
                    </span>
                    <span className="text-gray-600 flex-1 truncate">{m.reasoning}</span>
                    <button
                      onClick={() => onAcceptMapping(m)}
                      className="px-1.5 py-0.5 bg-green-900/30 hover:bg-green-800/40 text-green-400 rounded text-[10px]"
                    >
                      Accept
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {llmResult && llmResult.status === 'error' && (
        <p className="mt-2 text-xs text-red-400">Error: {llmResult.error}</p>
      )}
    </div>
  );
}


function TokenChip({ token, onClick }: { token: DecodedToken; onClick: () => void }) {
  if (/^[^\w]+$/.test(token.original)) {
    return <span className="text-sm text-gray-500">{token.original}</span>;
  }

  if (token.mapped) {
    const conf = token.confidence;
    let colorClass = 'bg-green-900/30 text-green-300 border-green-700/40';
    if (conf < 0.6) colorClass = 'bg-yellow-900/30 text-yellow-300 border-yellow-700/40';
    if (conf < 0.4) colorClass = 'bg-orange-900/30 text-orange-300 border-orange-700/40';

    return (
      <button
        onClick={onClick}
        className={`px-1.5 py-0.5 rounded border text-sm cursor-pointer hover:brightness-125 transition group relative ${colorClass}`}
        title={`${token.original} → ${token.decoded} (${(conf * 100).toFixed(0)}% ${token.signal})`}
      >
        <span>{token.decoded}</span>
        <span className="hidden group-hover:inline text-[10px] text-gray-400 ml-1">
          [{token.original}]
        </span>
      </button>
    );
  }

  return (
    <button
      onClick={onClick}
      className="px-1.5 py-0.5 rounded border border-purple-700/40 bg-purple-900/20 text-sm text-purple-300 cursor-pointer hover:bg-purple-800/30 transition"
      title={`Unmapped: ${token.original}`}
    >
      {token.original}
    </button>
  );
}
