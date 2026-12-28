/* ==========================================================================
   UI helpers: toasts, modals, theme, markdown, icons, formatting, loading.
   ========================================================================== */
(function () {
  'use strict';

  const ICONS = {
    dashboard: '<rect x="3" y="3" width="7" height="9"/><rect x="14" y="3" width="7" height="5"/><rect x="14" y="12" width="7" height="9"/><rect x="3" y="16" width="7" height="5"/>',
    documents: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    notes: '<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z"/>',
    quiz: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    flashcards: '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 3H8a2 2 0 0 0-2 2v2"/><path d="M7 12h4"/><path d="M7 16h8"/>',
    viz: '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    graph: '<circle cx="5" cy="6" r="3"/><circle cx="19" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><line x1="7.5" y1="7.7" x2="10.5" y2="16"/><line x1="16.5" y1="7.7" x2="13.5" y2="16"/>',
    syllabus: '<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
    analytics: '<path d="M3 3v18h18"/><path d="M18.7 8l-5.1 5.2-2.8-2.7L7 14.3"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6h.09A1.65 1.65 0 0 0 10 3.09V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
  };

  const UI = {
    icon(name, cls = '') {
      return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ''}</svg>`;
    },

    esc(value) {
      if (value === null || value === undefined) return '';
      return String(value).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    },

    markdown(text) {
      if (!text) return '';
      try {
        const blocks = [];
        // Replace fenced ```mermaid ... ``` blocks with placeholders before marked runs
        const preprocessed = String(text).replace(/```mermaid\s*\n([\s\S]*?)```/gi, (_, code) => {
          const idx = blocks.length;
          blocks.push(code.trim());
          return `\n\n@@MERMAID_BLOCK_${idx}@@\n\n`;
        });
        let html = marked.parse(preprocessed, { breaks: true, gfm: true });
        blocks.forEach((code, idx) => {
          const encoded = this.esc(code);
          const widget = `<div class="mermaid-box" data-mermaid-pending="1">` +
            `<div class="mermaid-toolbar"><span>Diagram (Mermaid)</span>` +
            `<button type="button" class="mermaid-copy rounded px-1.5 py-0.5 font-medium hover:bg-slate-200 dark:hover:bg-slate-800" data-code="${encoded}">Copy code</button></div>` +
            `<div class="mermaid-render"><pre class="mermaid">${encoded}</pre></div></div>`;
          html = html.replace(new RegExp(`<p>\\s*@@MERMAID_BLOCK_${idx}@@\\s*<\\/p>|@@MERMAID_BLOCK_${idx}@@`, 'g'), widget);
        });
        return html;
      } catch (_) {
        return `<p>${this.esc(text)}</p>`;
      }
    },

    _mermaidSeq: 0,
    async renderMermaid(container) {
      if (!container) return;
      const boxes = container.querySelectorAll('.mermaid-box[data-mermaid-pending="1"]');
      if (!boxes.length) return;

      container.querySelectorAll('.mermaid-copy').forEach((btn) => {
        if (btn._bound) return;
        btn._bound = true;
        btn.onclick = () => {
          const raw = btn.dataset.code || '';
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(raw).then(() => UI.toast('Diagram code copied.', 'success')).catch(() => {});
          }
        };
      });

      if (!window.mermaid) return;
      const dark = document.documentElement.classList.contains('dark');
      try {
        window.mermaid.initialize({
          startOnLoad: false,
          securityLevel: 'loose',
          theme: dark ? 'dark' : 'default',
          fontFamily: 'Inter, ui-sans-serif, system-ui, sans-serif',
        });
      } catch (_) {}

      for (const box of boxes) {
        box.removeAttribute('data-mermaid-pending');
        const target = box.querySelector('.mermaid-render');
        const pre = box.querySelector('pre.mermaid');
        if (!target || !pre) continue;
        const code = pre.textContent || '';
        const id = `mmd_${Date.now()}_${++this._mermaidSeq}`;
        try {
          const { svg } = await window.mermaid.render(id, code);
          target.innerHTML = svg;
        } catch (_) {
          // Graceful fallback: show formatted code if Mermaid syntax is imperfect
          target.innerHTML = `<pre class="text-xs overflow-x-auto"><code>${this.esc(code)}</code></pre>` +
            `<p class="mt-1 text-[11px] text-amber-500">Could not render diagram visually — showing Mermaid source.</p>`;
        }
      }
    },

    /* ------------------------- toasts ------------------------- */
    toast(message, type = 'info', timeout = 4200) {
      const colors = {
        success: 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-200',
        error: 'border-red-200 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950/70 dark:text-red-200',
        warning: 'border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/70 dark:text-amber-200',
        info: 'border-slate-200 bg-white text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100',
      };
      const iconMap = { success: '✓', error: '✕', warning: '!', info: 'i' };
      const el = document.createElement('div');
      el.className = `animate-slide-in flex items-start gap-3 rounded-xl border px-4 py-3 text-sm shadow-lg ${colors[type] || colors.info}`;
      el.innerHTML = `<span class="mt-0.5 flex h-5 w-5 flex-none items-center justify-center rounded-full bg-black/5 text-xs font-bold dark:bg-white/10">${iconMap[type] || 'i'}</span><span class="flex-1">${this.esc(message)}</span>`;
      const container = document.getElementById('toast-container');
      container.appendChild(el);
      setTimeout(() => {
        el.style.transition = 'opacity .3s, transform .3s';
        el.style.opacity = '0';
        el.style.transform = 'translateX(20px)';
        setTimeout(() => el.remove(), 300);
      }, timeout);
    },

    /* ------------------------- modal ------------------------- */
    modal({ title, body, actions = [], size = 'lg' }) {
      const root = document.getElementById('modal-root');
      const widths = { sm: 'max-w-md', md: 'max-w-xl', lg: 'max-w-3xl', xl: 'max-w-5xl' };
      root.innerHTML = `
        <div class="card w-full ${widths[size] || widths.lg} max-h-[90vh] animate-fade-in overflow-hidden">
          <div class="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
            <h3 class="text-base font-semibold">${this.esc(title)}</h3>
            <button data-modal-close class="rounded-lg p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <div class="max-h-[70vh] overflow-y-auto p-5">${body}</div>
          <div class="flex justify-end gap-2 border-t border-slate-200 px-5 py-3 dark:border-slate-800" data-modal-actions></div>
        </div>`;
      root.classList.remove('hidden');
      root.classList.add('flex');

      const actionsEl = root.querySelector('[data-modal-actions]');
      if (actions.length) {
        actions.forEach((action, i) => {
          const btn = document.createElement('button');
          btn.textContent = action.label;
          btn.className = action.primary
            ? 'rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700'
            : 'rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800';
          btn.onclick = () => { if (!action.onClick || action.onClick(root) !== false) this.closeModal(); };
          actionsEl.appendChild(btn);
          if (action.autofocus) setTimeout(() => btn.focus(), 50);
        });
      } else {
        actionsEl.remove();
      }

      const close = () => this.closeModal();
      root.querySelectorAll('[data-modal-close]').forEach((b) => (b.onclick = close));
      root.onclick = (e) => { if (e.target === root) close(); };
      this._escHandler && document.removeEventListener('keydown', this._escHandler);
      this._escHandler = (e) => { if (e.key === 'Escape') close(); };
      document.addEventListener('keydown', this._escHandler);
      return root;
    },

    closeModal() {
      const root = document.getElementById('modal-root');
      root.classList.add('hidden');
      root.classList.remove('flex');
      root.innerHTML = '';
      if (this._escHandler) document.removeEventListener('keydown', this._escHandler);
    },

    confirm(message, { title = 'Please confirm', confirmLabel = 'Confirm', danger = false } = {}) {
      return new Promise((resolve) => {
        this.modal({
          title,
          size: 'sm',
          body: `<p class="text-sm text-slate-600 dark:text-slate-300">${this.esc(message)}</p>`,
          actions: [
            { label: 'Cancel', onClick: () => resolve(false) },
            { label: confirmLabel, primary: !danger, onClick: () => { resolve(true); } },
          ],
        });
      });
    },

    /* ------------------------- states ------------------------- */
    loading(message = 'Loading…') {
      return `<div class="flex flex-col items-center justify-center gap-3 py-20 text-slate-400">
        <span class="spinner text-brand-500"></span><p class="text-sm">${this.esc(message)}</p></div>`;
    },

    skeletonCards(count = 4, height = 'h-28') {
      return `<div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">${Array.from({ length: count }).map(() => `<div class="skeleton ${height}"></div>`).join('')}</div>`;
    },

    empty({ icon = 'documents', title = 'Nothing here yet', message = '', action = '' }) {
      return `<div class="flex flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-slate-200 py-16 text-center dark:border-slate-800">
        <div class="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400 dark:bg-slate-800">${this.icon(icon, 'h-7 w-7')}</div>
        <h3 class="text-base font-semibold">${this.esc(title)}</h3>
        ${message ? `<p class="max-w-md text-sm text-slate-400">${this.esc(message)}</p>` : ''}
        ${action}
      </div>`;
    },

    error(message) {
      return `<div class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">${this.esc(message)}</div>`;
    },

    /* ------------------------- formatting ------------------------- */
    formatDate(value) {
      if (!value) return '';
      const d = new Date(value.endsWith && !value.endsWith('Z') ? value : value);
      if (isNaN(d)) return value;
      return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    },

    formatBytes(bytes) {
      if (!bytes) return '0 B';
      const units = ['B', 'KB', 'MB', 'GB'];
      const i = Math.floor(Math.log(bytes) / Math.log(1024));
      return `${(bytes / Math.pow(1024, i)).toFixed(i ? 1 : 0)} ${units[i]}`;
    },

    statusColor(status) {
      return {
        ready: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-300',
        processing: 'bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-300',
        pending: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
        failed: 'bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300',
      }[status] || 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300';
    },

    progressBar(pct, color = 'bg-brand-600') {
      return `<div class="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div class="h-full rounded-full ${color} transition-all duration-500" style="width:${Math.max(0, Math.min(100, pct))}%"></div></div>`;
    },

    /* ------------------------- theme ------------------------- */
    applyTheme() {
      const stored = localStorage.getItem('study_companion_theme');
      const dark = stored ? stored === 'dark' : true;
      document.documentElement.classList.toggle('dark', dark);
    },
    toggleTheme() {
      const dark = !document.documentElement.classList.contains('dark');
      document.documentElement.classList.toggle('dark', dark);
      localStorage.setItem('study_companion_theme', dark ? 'dark' : 'light');
      document.dispatchEvent(new CustomEvent('theme:changed'));
    },

    /* ------------------------- misc ------------------------- */
    debounce(fn, wait = 350) {
      let t;
      return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), wait); };
    },

    escapeAttr(value) { return this.esc(value); },
  };

  window.UI = UI;
})();
