const API = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || res.statusText);
  }
  return res.json();
}

// --- Posts ---

export interface PostListItem {
  id: number;
  url: string;
  title: string | null;
  date: string | null;
  author: string | null;
  labels: string[] | null;
  parsed_at: string | null;
  section_count: number | null;
  conlang_sections: number | null;
  decode_progress: number | null;
}

export interface PostSection {
  id: number;
  section_order: number;
  section_type: string;
  raw_text: string;
  decoded_text: string | null;
  confidence: number | null;
  notes: string | null;
}

export interface Post {
  id: number;
  url: string;
  title: string | null;
  date: string | null;
  author: string | null;
  labels: string[] | null;
  sections: PostSection[];
}

export interface DecodedToken {
  original: string;
  decoded: string | null;
  confidence: number;
  signal: string | null;
  dict_id: number | null;
  mapped: boolean;
}

export interface DecodedSection {
  id: number;
  section_order: number;
  section_type: string;
  raw_text: string;
  decoded_text: string | null;
  tokens: DecodedToken[];
  confidence: number;
  mapped_ratio: number;
}

export interface DecodedPost {
  id: number;
  url: string;
  title: string | null;
  date: string | null;
  author: string | null;
  labels: string[] | null;
  sections: DecodedSection[];
}

export const getPosts = (skip = 0, limit = 50) =>
  request<PostListItem[]>(`/posts?skip=${skip}&limit=${limit}`);

export const getPost = (id: number) =>
  request<Post>(`/posts/${id}`);

export const getDecodedPost = (id: number) =>
  request<DecodedPost>(`/posts/${id}/decoded`);

export const ingestPosts = () =>
  request<{ status: string; message: string }>('/posts/ingest', { method: 'POST' });

// --- Dictionary ---

export interface DictEntry {
  id: number;
  variant: string;
  conlang: string;
  english: string;
  confidence: number;
  signal: string;
  notes: string | null;
  created_at: string | null;
  updated_at: string | null;
  sources: { id: number; post_id: number | null; context: string | null }[];
}

export interface DictEntryCreate {
  conlang: string;
  english: string;
  confidence?: number;
  signal?: string;
  notes?: string;
  variant?: string;
}

export const getDictionary = (params?: {
  min_confidence?: number;
  signal?: string;
  search?: string;
  limit?: number;
}) => {
  const qs = new URLSearchParams();
  if (params?.min_confidence) qs.set('min_confidence', String(params.min_confidence));
  if (params?.signal) qs.set('signal', String(params.signal));
  if (params?.search) qs.set('search', params.search);
  if (params?.limit) qs.set('limit', String(params.limit));
  return request<DictEntry[]>(`/dictionary?${qs}`);
};

export const createDictEntry = (entry: DictEntryCreate) =>
  request<DictEntry>('/dictionary', { method: 'POST', body: JSON.stringify(entry) });

export const updateDictEntry = (id: number, update: Partial<DictEntryCreate>) =>
  request<DictEntry>(`/dictionary/${id}`, { method: 'PUT', body: JSON.stringify(update) });

export const deleteDictEntry = (id: number) =>
  request<{ status: string }>(`/dictionary/${id}`, { method: 'DELETE' });

export const importDictionary = (data: { variant?: string; entries: DictEntryCreate[] }) =>
  request<{ imported: number; updated: number; total: number }>('/dictionary/import', {
    method: 'POST',
    body: JSON.stringify(data),
  });

// --- Tokens ---

export interface TokenFrequency {
  token: string;
  count: number;
  mapped: boolean;
  english: string | null;
  confidence: number | null;
}

export interface TokenContext {
  post_id: number;
  post_title: string | null;
  section_id: number;
  position: number;
  context: string;
}

export const getTokenFrequency = (params?: { limit?: number; post_id?: number }) => {
  const qs = new URLSearchParams();
  if (params?.limit) qs.set('limit', String(params.limit));
  if (params?.post_id) qs.set('post_id', String(params.post_id));
  return request<TokenFrequency[]>(`/tokens/frequency?${qs}`);
};

export const getUnmappedTokens = (params?: { min_count?: number; limit?: number }) => {
  const qs = new URLSearchParams();
  if (params?.min_count) qs.set('min_count', String(params.min_count));
  if (params?.limit) qs.set('limit', String(params.limit));
  return request<TokenFrequency[]>(`/tokens/unmapped?${qs}`);
};

export const getTokenContexts = (token: string, limit = 50) =>
  request<TokenContext[]>(`/tokens/${encodeURIComponent(token)}/contexts?limit=${limit}`);

export const getTokenStats = () =>
  request<{
    total_occurrences: number;
    unique_tokens: number;
    mapped_tokens: number;
    unmapped_tokens: number;
    coverage: number;
  }>('/tokens/stats');

// --- Stones ---

export interface Stone {
  id: number;
  title: string;
  author: string | null;
  year: number | null;
  match_confidence: number | null;
  post_id: number | null;
  notes: string | null;
}

export const getStones = () => request<Stone[]>('/stones');

export const createStone = (stone: Omit<Stone, 'id'>) =>
  request<Stone>('/stones', { method: 'POST', body: JSON.stringify(stone) });

// --- LLM Decode ---

export interface ProposedMapping {
  conlang: string;
  english: string;
  confidence: number;
  reasoning: string;
}

export interface GapFillResult {
  section_id: number;
  status: string;
  full_translation?: string;
  proposed_mappings: ProposedMapping[];
  error?: string;
}

export interface StoneCandidate {
  title: string;
  author: string | null;
  year: number | null;
  confidence: number;
  reasoning: string;
  search_query?: string;
}

export const gapFillDecode = (post_id: number, section_id?: number) =>
  request<{ post_id: number; results: GapFillResult[] }>('/decode/gap-fill', {
    method: 'POST',
    body: JSON.stringify({ post_id, section_id }),
  });

export const stoneMatch = (post_id: number) =>
  request<{ post_id: number; topic_analysis: string; candidates: StoneCandidate[] }>('/decode/stone-match', {
    method: 'POST',
    body: JSON.stringify({ post_id }),
  });

export const bulkPropose = (min_count = 5, limit = 20) =>
  request<{ proposed: ProposedMapping[]; tokens_analyzed: number }>('/decode/bulk-propose', {
    method: 'POST',
    body: JSON.stringify({ min_count, limit }),
  });

export const analyzeMorphology = () =>
  request<{
    patterns: { pattern: string; english_equivalent: string; examples: string[]; confidence: number }[];
    derived_mappings: ProposedMapping[];
  }>('/decode/morphology', { method: 'POST' });

export const acceptMapping = (mapping: { conlang: string; english: string; confidence: number; signal?: string; notes?: string }) =>
  request<{ status: string; id: number }>('/decode/accept', {
    method: 'POST',
    body: JSON.stringify(mapping),
  });
