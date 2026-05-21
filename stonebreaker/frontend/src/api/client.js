import axios from 'axios';

const client = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Response interceptor for error handling
client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.code === 'ERR_NETWORK' || error.code === 'ECONNABORTED') {
      error.userMessage = 'Cannot connect to STONEBREAKER backend. Is the server running?';
    } else if (error.response) {
      const status = error.response.status;
      if (status === 404) {
        error.userMessage = 'Resource not found.';
      } else if (status === 422) {
        error.userMessage = 'Invalid request parameters.';
      } else if (status >= 500) {
        error.userMessage = 'Server error. Please try again later.';
      } else {
        error.userMessage = error.response.data?.detail || 'An error occurred.';
      }
    } else {
      error.userMessage = 'An unexpected error occurred.';
    }
    return Promise.reject(error);
  }
);

// --- Posts ---
export const getPosts = (params = {}) =>
  client.get('/posts', { params }).then((r) => r.data);

export const getPost = (id) =>
  client.get(`/posts/${id}`).then((r) => r.data);

export const getPostDecoded = (id) =>
  client.get(`/posts/${id}/decoded`).then((r) => r.data);

export const triggerIngest = (data) =>
  client.post('/posts/ingest', data).then((r) => r.data);

export const addSectionNote = (postId, sectionId, data) =>
  client.post(`/posts/${postId}/sections/${sectionId}/note`, data).then((r) => r.data);

// --- Variants ---
export const getVariants = () =>
  client.get('/variants').then((r) => r.data);

export const getVariant = (name) =>
  client.get(`/variants/${encodeURIComponent(name)}`).then((r) => r.data);

export const getVariantPosts = (name, params = {}) =>
  client.get(`/variants/${encodeURIComponent(name)}/posts`, { params }).then((r) => r.data);

// --- Dictionary ---
export const getDictionary = (params = {}) =>
  client.get('/dictionary', { params }).then((r) => r.data);

export const getVariantDictionary = (variant) =>
  client.get(`/dictionary/${encodeURIComponent(variant)}`).then((r) => r.data);

export const createDictionaryEntry = (data) =>
  client.post('/dictionary', data).then((r) => r.data);

export const updateDictionaryEntry = (id, data) =>
  client.put(`/dictionary/${id}`, data).then((r) => r.data);

export const deleteDictionaryEntry = (id) =>
  client.delete(`/dictionary/${id}`).then((r) => r.data);

export const confirmDictionaryEntry = (id) =>
  client.post(`/dictionary/${id}/confirm`).then((r) => r.data);

export const exportDictionary = (variant) =>
  client.get(`/dictionary/export/${encodeURIComponent(variant)}`).then((r) => r.data);

export const importDictionary = (data) =>
  client.post('/dictionary/import', data).then((r) => r.data);

export const getCandidates = (variant, token) =>
  client.get(`/dictionary/candidates/${encodeURIComponent(variant)}/${encodeURIComponent(token)}`).then((r) => r.data);

export const acceptCandidate = (candidateId) =>
  client.post(`/dictionary/accept/${candidateId}`).then((r) => r.data);

// --- Tokens ---
export const getTokenFrequency = (variant) =>
  client.get(`/tokens/frequency/${encodeURIComponent(variant)}`).then((r) => r.data);

export const getTokenOccurrences = (variant, token) =>
  client.get(`/tokens/${encodeURIComponent(variant)}/${encodeURIComponent(token)}`).then((r) => r.data);

export const getUnmappedTokens = (variant) =>
  client.get(`/tokens/unmapped/${encodeURIComponent(variant)}`).then((r) => r.data);

export const compareToken = (params) =>
  client.get('/tokens/compare', { params }).then((r) => r.data);

// --- AI ---
export const getAIStatus = () =>
  client.get('/ai/status').then((r) => r.data);

export const suggestToken = (data) =>
  client.post('/ai/suggest-token', data).then((r) => r.data);

export const approximateSection = (data) =>
  client.post('/ai/approximate-section', data).then((r) => r.data);

export const batchSuggestTokens = (data) =>
  client.post('/ai/batch-suggest', data).then((r) => r.data);

export const updateAIProvider = (data) =>
  client.post('/ai/config/provider', data).then((r) => r.data);

export const updateAIRole = (data) =>
  client.post('/ai/config/role', data).then((r) => r.data);

// --- Stones ---
export const getStones = (params = {}) =>
  client.get('/stones', { params }).then((r) => r.data);

export const getStone = (id) =>
  client.get(`/stones/${id}`).then((r) => r.data);

export const getStoneMatches = (postId) =>
  client.get(`/stones/matches/${postId}`).then((r) => r.data);

export default client;
