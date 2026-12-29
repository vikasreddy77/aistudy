/* ==========================================================================
   Application shell: auth, routing, navigation, shared state.
   ========================================================================== */
(function () {
  'use strict';

  const NAV = [
    { route: 'dashboard', label: 'Dashboard', icon: 'dashboard', subtitle: 'Your study overview' },
    { route: 'documents', label: 'My Documents', icon: 'documents', subtitle: 'Upload and manage PDFs' },
    { route: 'chat', label: 'AI Chat', icon: 'chat', subtitle: 'Ask questions about your PDFs' },
    { route: 'notes', label: 'AI Notes', icon: 'notes', subtitle: 'Generate study notes' },
    { route: 'quiz', label: 'Quiz Generator', icon: 'quiz', subtitle: 'Test your knowledge' },
    { route: 'flashcards', label: 'Flashcards', icon: 'flashcards', subtitle: 'Revise with flip cards' },
    { route: 'viz', label: 'AI Visualizations', icon: 'viz', subtitle: 'Diagrams from your material' },
    { route: 'kg', label: 'Knowledge Graph', icon: 'graph', subtitle: 'Explore concept relationships' },
    { route: 'syllabus', label: 'Syllabus Matcher', icon: 'syllabus', subtitle: 'Compare material vs syllabus' },
    { route: 'analytics', label: 'Learning Analytics', icon: 'analytics', subtitle: 'Progress and performance' },
    { route: 'settings', label: 'Settings', icon: 'settings', subtitle: 'Account and configuration' },
  ];

  const VIEWS = {
    dashboard: () => window.ViewsDashboard,
    documents: () => window.ViewsDocuments,
    chat: () => window.ViewsChat,
    notes: () => window.ViewsNotes,
    quiz: () => window.ViewsQuiz,
    flashcards: () => window.ViewsFlashcards,
    viz: () => window.ViewsViz,
    kg: () => window.ViewsKg,
    syllabus: () => window.ViewsSyllabus,
    analytics: () => window.ViewsAnalytics,
    settings: () => window.ViewsSettings,
  };

  const App = {
    currentRoute: null,
    system: null,
    documents: [],
    authMode: 'login',

    /* ------------------------------------------------------------------ */
    async init() {
      UI.applyTheme();
      Api.load();
      this.bindChrome();

      try { this.system = await Api.systemStatus(); } catch (_) { this.system = null; }
      this.renderAiBadge();
      this.setupGoogleSignIn();

      document.addEventListener('auth:expired', () => {
        this.showAuth();
        UI.toast('Your session expired. Please sign in again.', 'warning');
      });

      if (Api.isAuthenticated) {
        try {
          const user = await Api.me();
          Api.updateUser(user);
          this.enterApp();
        } catch (_) {
          Api.clear();
          this.showAuth();
        }
      } else {
        this.showAuth();
      }
    },

    bindChrome() {
      document.getElementById('theme-toggle').onclick = () => UI.toggleTheme();
      document.getElementById('menu-toggle').onclick = () => this.toggleSidebar(true);
      document.getElementById('sidebar-overlay').onclick = () => this.toggleSidebar(false);

      const userBtn = document.getElementById('user-menu-btn');
      const userMenu = document.getElementById('user-menu');
      userBtn.onclick = (e) => { e.stopPropagation(); userMenu.classList.toggle('hidden'); };
      document.addEventListener('click', () => userMenu.classList.add('hidden'));
      userMenu.addEventListener('click', () => userMenu.classList.add('hidden'));

      document.getElementById('logout-btn').onclick = () => {
        Api.clear();
        UI.toast('Signed out.', 'info');
        this.showAuth();
      };
      document.querySelectorAll('[data-route]').forEach((el) => {
        el.addEventListener('click', () => this.navigate(el.dataset.route));
      });

      this.bindAuth();
      window.addEventListener('hashchange', () => this.route());
    },

    /* ------------------------------------------------------------------ */
    bindAuth() {
      const setMode = (mode) => {
        this.authMode = mode;
        document.querySelectorAll('.auth-tab').forEach((t) => t.classList.toggle('active', t.dataset.authTab === mode));
        document.getElementById('auth-username-wrap').classList.toggle('hidden', mode !== 'register');
        document.getElementById('auth-fullname-wrap').classList.toggle('hidden', mode !== 'register');
        document.getElementById('auth-submit').textContent = mode === 'register' ? 'Create account' : 'Sign in';
        document.getElementById('google-signin-wrap').classList.toggle('hidden', mode !== 'login');
        document.getElementById('auth-error').classList.add('hidden');
        const pw = document.querySelector('#auth-form [name=password]');
        pw.autocomplete = mode === 'register' ? 'new-password' : 'current-password';
      };
      document.querySelectorAll('[data-auth-tab]').forEach((tab) => (tab.onclick = () => setMode(tab.dataset.authTab)));
      setMode('login');

      document.getElementById('auth-form').onsubmit = async (e) => {
        e.preventDefault();
        const form = e.target;
        const errorEl = document.getElementById('auth-error');
        const submit = document.getElementById('auth-submit');
        errorEl.classList.add('hidden');
        submit.disabled = true;
        const original = submit.textContent;
        submit.textContent = 'Please wait…';
        try {
          const email = form.email.value.trim();
          const password = form.password.value;
          const result = this.authMode === 'register'
            ? await Api.register({ email, username: form.username.value.trim(), password, full_name: form.full_name.value.trim() || null })
            : await Api.login(email, password);
          Api.saveSession(result.access_token, result.user);
          form.reset();
          UI.toast(`Welcome${result.user.full_name ? ', ' + result.user.full_name : ''}!`, 'success');
          this.enterApp();
        } catch (err) {
          errorEl.textContent = err.message || 'Authentication failed.';
          errorEl.classList.remove('hidden');
        } finally {
          submit.disabled = false;
          submit.textContent = original;
        }
      };
    },

    setupGoogleSignIn() {
      const wrap = document.getElementById('google-signin-wrap');
      const button = document.getElementById('google-signin-button');
      const clientId = this.system && this.system.google_client_id;
      if (!wrap || !button) return;
      if (!clientId) {
        wrap.classList.remove('hidden');
        button.innerHTML = '<p class="text-center text-xs text-slate-500">Google sign-in is not configured yet.</p>';
        return;
      }
      const render = () => {
        if (!window.google || !window.google.accounts || !window.google.accounts.id) return false;
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: async (response) => {
            const errorEl = document.getElementById('auth-error');
            const submit = document.getElementById('auth-submit');
            try {
              errorEl.classList.add('hidden');
              submit.disabled = true;
              const result = await Api.googleLogin(response.credential);
              Api.saveSession(result.access_token, result.user);
              UI.toast('Google sign-in successful.', 'success');
              this.enterApp();
            } catch (err) {
              errorEl.textContent = err.message || 'Google sign-in failed.';
              errorEl.classList.remove('hidden');
            } finally {
              submit.disabled = false;
            }
          },
        });
        button.innerHTML = '';
        window.google.accounts.id.renderButton(button, { theme: 'outline', size: 'large', width: 320, text: 'continue_with' });
        wrap.classList.remove('hidden');
        return true;
      };
      if (render()) return;
      let attempts = 0;
      const timer = window.setInterval(() => {
        attempts += 1;
        if (render() || attempts >= 20) window.clearInterval(timer);
      }, 250);
    },

    showAuth() {
      UI.closeModal();
      document.getElementById('auth-screen').classList.remove('hidden');
      document.getElementById('auth-screen').classList.add('flex');
      document.getElementById('app-shell').classList.add('hidden');
    },

    enterApp() {
      document.getElementById('auth-screen').classList.add('hidden');
      document.getElementById('auth-screen').classList.remove('flex');
      document.getElementById('app-shell').classList.remove('hidden');
      this.renderUser();
      this.renderNav();
      if (!window.location.hash || !VIEWS[window.location.hash.slice(2)]) this.navigate('dashboard', true);
      else this.route();
      this.refreshDocuments();
    },

    renderUser() {
      const user = Api.user || {};
      const name = user.full_name || user.username || 'Student';
      document.getElementById('user-name').textContent = name;
      document.getElementById('user-menu-name').textContent = name;
      document.getElementById('user-menu-email').textContent = user.email || '';
      document.getElementById('user-avatar').textContent = (name[0] || '?').toUpperCase();
    },

    renderNav() {
      const nav = document.getElementById('nav');
      nav.innerHTML = NAV.map((item) => `
        <a href="#/${item.route}" class="nav-item" data-nav="${item.route}">
          ${UI.icon(item.icon)}
          <span>${item.label}</span>
        </a>`).join('');
    },

    renderAiBadge() {
      const badge = document.getElementById('ai-badge');
      if (this.system && this.system.ai_enabled === false) {
        badge.className = 'flex items-center gap-1.5 rounded-full bg-amber-100 px-3 py-1.5 text-xs font-medium text-amber-700 dark:bg-amber-900/40 dark:text-amber-300';
        badge.innerHTML = `<span class="h-1.5 w-1.5 rounded-full bg-amber-500"></span>AI key not set`;
        badge.title = 'Set GROQ_API_KEY in .env to enable AI features';
      } else if (this.system) {
        badge.className = 'flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1.5 text-xs font-medium text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300';
        badge.innerHTML = `<span class="h-1.5 w-1.5 rounded-full bg-emerald-500"></span>AI ready`;
      } else {
        badge.classList.add('hidden');
      }
    },

    toggleSidebar(open) {
      document.getElementById('sidebar').classList.toggle('-translate-x-full', !open);
      document.getElementById('sidebar-overlay').classList.toggle('hidden', !open);
    },

    navigate(route, force = false) {
      if (force || `#/${route}` === window.location.hash) {
        window.location.hash = `#/${route}`;
        this.route();
      } else {
        window.location.hash = `#/${route}`;
      }
      this.toggleSidebar(false);
    },

    route() {
      const route = (window.location.hash || '#/dashboard').slice(2) || 'dashboard';
      const meta = NAV.find((n) => n.route === route) || NAV[0];
      this.currentRoute = meta.route;

      document.querySelectorAll('[data-nav]').forEach((el) => el.classList.toggle('active', el.dataset.nav === meta.route));
      document.getElementById('page-title').textContent = meta.label;
      document.getElementById('page-subtitle').textContent = meta.subtitle;
      document.title = `${meta.label} · AI Study Companion`;

      const viewFactory = VIEWS[meta.route];
      const view = viewFactory && viewFactory();
      const container = document.getElementById('view');
      container.innerHTML = '';
      if (!view) { container.innerHTML = UI.empty({ title: 'Page not found' }); return; }
      try {
        view.render(container, this);
      } catch (err) {
        console.error(err);
        container.innerHTML = UI.error(err.message || 'Failed to render this page.');
      }
    },

    /* ------------------------------------------------------------------ */
    /* Shared state & helpers                                             */
    /* ------------------------------------------------------------------ */
    async refreshDocuments() {
      try {
        this.documents = await Api.listDocuments();
      } catch (_) { this.documents = []; }
      return this.documents;
    },

    readyDocuments(kinds) {
      return (this.documents || []).filter((d) => d.status === 'ready' && (!kinds || kinds.includes(d.doc_kind)));
    },

    handleError(err) {
      console.error(err);
      if (err && err.isAiNotConfigured) {
        UI.toast('AI is not configured. Add GROQ_API_KEY to the .env file and restart the server.', 'warning', 7000);
      } else {
        UI.toast(err && err.message ? err.message : 'Something went wrong.', 'error');
      }
    },

    documentOptions(documents, { selected = [], kind = null } = {}) {
      const list = documents || [];
      if (!list.length) return '<option value="" disabled selected>No ready documents — upload a PDF first</option>';
      return list.map((d) => {
        const docId = kind ? `data-kind="${kind}"` : '';
        return `<option value="${d.id}" ${docId} ${selected.includes(d.id) ? 'selected' : ''}>${UI.esc(d.title || d.original_filename)}</option>`;
      }).join('');
    },

    documentCheckboxes(documents, name, preselected = []) {
      if (!documents.length) {
        return `<p class="rounded-lg border border-dashed border-slate-300 px-3 py-2 text-sm text-slate-400 dark:border-slate-700">No ready documents. Upload a PDF first.</p>`;
      }
      return `<div class="max-h-40 space-y-1.5 overflow-y-auto pr-1">${documents.map((d) => `
        <label class="flex cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 hover:bg-slate-50 dark:hover:bg-slate-800">
          <input type="checkbox" name="${name}" value="${d.id}" ${preselected.includes(d.id) ? 'checked' : ''}
            class="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 dark:border-slate-600" />
          <span class="flex-1 truncate text-sm">${UI.esc(d.title || d.original_filename)}</span>
          <span class="text-xs text-slate-400">${d.page_count}p</span>
        </label>`).join('')}</div>`;
    },

    checkedValues(container, name) {
      return Array.from(container.querySelectorAll(`input[name="${name}"]:checked`)).map((c) => Number(c.value));
    },
  };

  window.App = App;
  document.addEventListener('DOMContentLoaded', () => App.init());
})();
