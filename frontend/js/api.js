/* ==========================================================================
   API client - all backend communication goes through here.
   ========================================================================== */
(function () {
  'use strict';

  const TOKEN_KEY = 'study_companion_token';
  const USER_KEY = 'study_companion_user';

  class ApiError extends Error {
    constructor(message, status, code, context) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
      this.code = code || 'error';
      this.context = context || {};
    }
    get isAiNotConfigured() { return this.code === 'ai_not_configured'; }
  }

  const Api = {
    base: 'https://ai-study-companion-f1rb.onrender.com',
    token: null,
    user: null,

    load() {
      this.token = localStorage.getItem(TOKEN_KEY);
      try { this.user = JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch (_) { this.user = null; }
      return this.token;
    },
    saveSession(token, user) {
      this.token = token;
      this.user = user;
      localStorage.setItem(TOKEN_KEY, token);
      localStorage.setItem(USER_KEY, JSON.stringify(user));
    },
    updateUser(user) {
      this.user = user;
      localStorage.setItem(USER_KEY, JSON.stringify(user));
    },
    clear() {
      this.token = null;
      this.user = null;
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    },
    get isAuthenticated() { return !!this.token; },

    async request(method, path, options = {}) {
      const { body, formData, query } = options;
      let url = `${this.base}${path}`;
      if (query) {
        const qs = new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== ''));
        if ([...qs].length) url += `?${qs}`;
      }
      const headers = {};
      if (this.token) headers['Authorization'] = `Bearer ${this.token}`;
      let payload;
      if (formData) {
        payload = formData; // let the browser set the multipart boundary
      } else if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
        payload = JSON.stringify(body);
      }

      let response;
      try {
        response = await fetch(url, { method, headers, body: payload });
      } catch (networkError) {
        throw new ApiError('Network error - the server could not be reached.', 0, 'network_error');
      }

      if (response.status === 204) return null;

      let data = null;
      const text = await response.text();
      if (text) { try { data = JSON.parse(text); } catch (_) { data = { detail: text }; } }

      if (!response.ok) {
        if (response.status === 401 && !path.startsWith('/api/auth')) {
          Api.clear();
          document.dispatchEvent(new CustomEvent('auth:expired'));
        }
        const detail = data && data.detail;
        let message = 'Something went wrong.';
        let code = 'error';
        let context = {};
        if (typeof detail === 'string') message = detail;
        else if (detail && typeof detail === 'object') {
          message = detail.message || message;
          code = detail.code || code;
          context = detail.context || {};
        } else if (Array.isArray(detail)) {
          message = detail.map((e) => e.msg || 'invalid').join(', ');
          code = 'validation_error';
        }
        throw new ApiError(message, response.status, code, context);
      }
      return data;
    },

    get(path, query) { return this.request('GET', path, { query }); },
    post(path, body) { return this.request('POST', path, { body }); },
    patch(path, body) { return this.request('PATCH', path, { body }); },
    del(path) { return this.request('DELETE', path); },
    upload(path, formData) { return this.request('POST', path, { formData }); },

    /* ---------------- auth ---------------- */
    register(payload) { return this.post('/api/auth/register', payload); },
    login(email, password) { return this.post('/api/auth/login', { email, password }); },
    me() { return this.get('/api/auth/me'); },
    updateMe(payload) { return this.patch('/api/auth/me', payload); },

    /* ---------------- system ---------------- */
    systemStatus() { return this.get('/api/system/status'); },

    /* ---------------- documents ---------------- */
    listDocuments(query) { return this.get('/api/documents', query); },
    getDocument(id, includePages = true) { return this.get(`/api/documents/${id}`, { include_pages: includePages }); },
    summarizeDocument(id) { return this.post(`/api/documents/${id}/summary`, {}); },
    documentStatus(id) { return this.get(`/api/documents/${id}/status`); },
    updateDocument(id, body) { return this.patch(`/api/documents/${id}`, body); },
    reprocessDocument(id) { return this.post(`/api/documents/${id}/reprocess`); },
    deleteDocument(id) { return this.del(`/api/documents/${id}`); },
    uploadDocument(file, docKind = 'material', onProgress) {
      return new Promise((resolve, reject) => {
        const form = new FormData();
        form.append('file', file);
        form.append('doc_kind', docKind);
        const xhr = new XMLHttpRequest();
        xhr.open('POST', `${this.base}/api/documents`);
        if (this.token) xhr.setRequestHeader('Authorization', `Bearer ${this.token}`);
        if (onProgress) {
          xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100)); };
        }
        xhr.onload = () => {
          let data = null;
          try { data = JSON.parse(xhr.responseText); } catch (_) {}
          if (xhr.status >= 200 && xhr.status < 300) resolve(data);
          else {
            const detail = data && data.detail;
            const message = (detail && (detail.message || detail)) || 'Upload failed.';
            reject(new ApiError(typeof message === 'string' ? message : 'Upload failed.', xhr.status, (detail && detail.code) || 'upload_error'));
          }
        };
        xhr.onerror = () => reject(new ApiError('Network error during upload.', 0, 'network_error'));
        xhr.send(form);
      });
    },

    /* ---------------- chat ---------------- */
    ask(payload) { return this.post('/api/chat/ask', payload); },
    askWithAttachments(question, documentIds, sessionId, files) {
      const form = new FormData();
      form.append('question', question || '');
      (documentIds || []).forEach((id) => form.append('document_ids', String(id)));
      if (sessionId) form.append('session_id', String(sessionId));
      files.forEach((file) => form.append('files', file));
      return this.upload('/api/chat/ask-with-attachments', form);
    },
    chatSessions() { return this.get('/api/chat/sessions'); },
    chatSession(id) { return this.get(`/api/chat/sessions/${id}`); },
    deleteChatSession(id) { return this.del(`/api/chat/sessions/${id}`); },

    /* ---------------- notes ---------------- */
    generateNote(payload) { return this.post('/api/notes', payload); },
    listNotes(query) { return this.get('/api/notes', query); },
    getNote(id) { return this.get(`/api/notes/${id}`); },
    deleteNote(id) { return this.del(`/api/notes/${id}`); },

    /* ---------------- quizzes ---------------- */
    generateQuiz(payload) { return this.post('/api/quizzes', payload); },
    listQuizzes() { return this.get('/api/quizzes'); },
    getQuiz(id) { return this.get(`/api/quizzes/${id}`); },
    submitQuiz(id, payload) { return this.post(`/api/quizzes/${id}/submit`, payload); },
    quizAttempt(id) { return this.get(`/api/quizzes/attempts/${id}`); },
    deleteQuiz(id) { return this.del(`/api/quizzes/${id}`); },

    /* ---------------- flashcards ---------------- */
    generateFlashcards(payload) { return this.post('/api/flashcards', payload); },
    listFlashcards(query) { return this.get('/api/flashcards', query); },
    flashcardStats() { return this.get('/api/flashcards/stats'); },
    reviewFlashcard(id, status) { return this.post(`/api/flashcards/${id}/review`, { status }); },
    deleteFlashcard(id) { return this.del(`/api/flashcards/${id}`); },

    /* ---------------- visualizations ---------------- */
    vizTypes() { return this.get('/api/visualizations/types'); },
    generateVisualization(payload) { return this.post('/api/visualizations', payload); },
    listVisualizations(query) { return this.get('/api/visualizations', query); },
    deleteVisualization(id) { return this.del(`/api/visualizations/${id}`); },

    /* ---------------- knowledge graph ---------------- */
    generateGraph(payload) { return this.post('/api/knowledge-graph', payload); },
    listGraphs(query) { return this.get('/api/knowledge-graph', query); },
    deleteGraph(id) { return this.del(`/api/knowledge-graph/${id}`); },

    /* ---------------- syllabus ---------------- */
    matchSyllabus(payload) { return this.post('/api/syllabus/match', payload); },
    listSyllabusAnalyses() { return this.get('/api/syllabus'); },

    /* ---------------- dashboard ---------------- */
    dashboard() { return this.get('/api/dashboard'); },
  };

  window.Api = Api;
  window.ApiError = ApiError;
})();
