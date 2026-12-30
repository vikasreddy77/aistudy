/* AI Chat with PDF (RAG) - grounded answers with page citations */
(function () {
  'use strict';

  window.ViewsChat = {
    _session: null,
    _docs: [],

    async render(el, app) {
      const docs = app.readyDocuments();
      this._session = null;
      this._docs = docs;

      el.innerHTML = `
        <div class="fade-enter grid gap-4 lg:grid-cols-[300px_1fr]">
          <!-- Sources + sessions -->
          <div class="space-y-4">
            <div class="card p-4">
              <h3 class="mb-2 text-sm font-semibold">Documents to search</h3>
              <div id="chat-docs">${app.documentCheckboxes(docs, 'chat-doc', docs.map((d) => d.id))}</div>
              <p class="mt-2 text-xs text-slate-400">Answers use the selected PDFs when relevant and cite pages; otherwise the assistant answers from general knowledge.</p>
            </div>
            <div class="card p-4">
              <div class="mb-2 flex items-center justify-between">
                <h3 class="text-sm font-semibold">Conversations</h3>
                <button id="chat-new" class="rounded-lg px-2 py-1 text-xs font-medium text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-900/30">New chat</button>
              </div>
              <div id="chat-sessions">${UI.loading()}</div>
            </div>
          </div>

          <!-- Conversation -->
          <div class="card flex h-[calc(100vh-9rem)] flex-col overflow-hidden">
            <div id="chat-scroll" class="flex-1 space-y-4 overflow-y-auto p-4">
              <div class="flex flex-col items-center justify-center gap-3 py-14 text-center text-slate-400">
                <div class="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-100 text-brand-600 dark:bg-brand-900/40 dark:text-brand-300">${UI.icon('chat', 'h-6 w-6')}</div>
                <p class="text-sm font-semibold text-slate-600 dark:text-slate-200">Ask me anything</p>
                <p class="max-w-md text-xs">Ask about your PDFs (answers cite page numbers), ask any general question like ChatGPT, or ask for a flowchart/diagram and it will render live right here.</p>
                <div class="mt-2 flex max-w-lg flex-wrap justify-center gap-2">
                  <button type="button" data-prompt="Create a flowchart showing how binary search works" class="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-brand-400 hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">Draw a flowchart</button>
                  <button type="button" data-prompt="Summarize the key concepts from my uploaded documents" class="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-brand-400 hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">Summarize my PDFs</button>
                  <button type="button" data-prompt="Explain Big-O notation with simple examples and a table" class="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-brand-400 hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">Explain with examples</button>
                  <button type="button" data-prompt="Give me 5 practice MCQ questions with answers and explanations" class="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:border-brand-400 hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">Quick practice quiz</button>
                </div>
              </div>
            </div>
            <div class="border-t border-slate-200 p-3 dark:border-slate-800">
              <div class="flex items-end gap-2">
                <input id="chat-attachment" type="file" accept="image/*,.pdf,.txt,.md,.doc,.docx" class="hidden" multiple />
              <textarea id="chat-input" rows="1" placeholder="Ask anything… (Enter to send, Shift+Enter for a new line)"
                  class="max-h-40 flex-1 resize-none rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/30 dark:border-slate-700 dark:bg-slate-800"></textarea>
                <button id="chat-attach" type="button" title="Attach image or document" class="flex h-11 w-11 flex-none items-center justify-center rounded-xl border border-slate-300 text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">＋</button>
                <button id="chat-summary" type="button" class="h-11 flex-none rounded-xl border border-slate-300 px-3 text-xs font-semibold text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800">Summary</button>
                <button id="chat-send" class="flex h-11 w-11 flex-none items-center justify-center rounded-xl bg-brand-600 text-white hover:bg-brand-700 disabled:opacity-50">
                  <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
                </button>
              </div>
              <p class="mt-1.5 px-1 text-xs text-slate-400">Answers may contain mistakes - always verify against the source pages.</p>
            </div>
          </div>
        </div>`;

      this.bind(el, app);
      this.loadSessions(app);
    },

    bind(el, app) {
      const input = document.getElementById('chat-input');
      const send = () => this.send(app);
      const attachmentInput = document.getElementById('chat-attachment');
      document.getElementById('chat-attach').onclick = () => attachmentInput.click();
      attachmentInput.onchange = () => {
        const files = Array.from(attachmentInput.files || []);
        this._attachments = files;
        const names = files.map(f => f.name).join(', ');
        document.getElementById('chat-attach').title = names || 'Attach image or document';
        UI.toast(files.length ? 'Attached: ' + names : 'Attachments cleared.', 'info');
      };
      document.getElementById('chat-summary').onclick = async () => {
        const ids = app.checkedValues(document.getElementById('chat-docs'), 'chat-doc');
        if (!ids.length) { UI.toast('Select at least one ready PDF in Documents to search.', 'warning'); return; }
        const button = document.getElementById('chat-summary');
        button.disabled = true;
        button.textContent = 'Summarising…';
        try {
          const summaries = [];
          for (const id of ids) {
            const result = await Api.summarizeDocument(id);
            summaries.push(result);
          }
          const output = summaries.map(s => '**' + (s.title || 'Document summary') + '**\\n\\n' + s.summary).join('\\n\\n---\\n\\n');
          if (document.getElementById('chat-scroll').querySelector('.text-center')) document.getElementById('chat-scroll').innerHTML = '';
          this.appendMessage('assistant', output, [], false, false, true);
          this.scrollDown();
        } catch (err) {
          UI.toast(err.message || 'Summary failed. Make sure the selected PDF is ready.', 'error', 6000);
        } finally {
          button.disabled = false;
          button.textContent = 'Summary';
        }
      };
      document.getElementById('chat-send').onclick = send;
      input.onkeydown = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
      };
      input.oninput = () => { input.style.height = 'auto'; input.style.height = Math.min(160, input.scrollHeight) + 'px'; };
      document.getElementById('chat-new').onclick = () => {
        this._session = null;
        document.getElementById('chat-scroll').innerHTML = `<div class="flex h-full items-center justify-center text-sm text-slate-400">New conversation started. Ask your first question or request a flowchart.</div>`;
        document.querySelectorAll('[data-session]').forEach((s) => s.classList.remove('bg-brand-50','dark:bg-brand-900/30'));
      };
      el.querySelectorAll('[data-prompt]').forEach((btn) => {
        btn.onclick = () => {
          input.value = btn.dataset.prompt || '';
          send();
        };
      });
    },

    async loadSessions(app) {
      const el = document.getElementById('chat-sessions');
      if (!el) return;
      try {
        const sessions = await Api.chatSessions();
        if (!sessions.length) { el.innerHTML = `<p class="py-4 text-center text-xs text-slate-400">No conversations yet.</p>`; return; }
        el.innerHTML = `<div class="space-y-1">${sessions.map((s) => `
          <div class="group flex items-center gap-1 rounded-lg" data-session="${s.id}">
            <button data-open="${s.id}" class="flex-1 truncate rounded-lg px-2.5 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800">${UI.esc(s.title)}</button>
            <button data-del="${s.id}" class="rounded-lg p-1.5 text-slate-400 opacity-0 hover:bg-red-50 hover:text-red-500 group-hover:opacity-100 dark:hover:bg-red-950/40">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
            </button>
          </div>`).join('')}</div>`;
        el.querySelectorAll('[data-open]').forEach((b) => (b.onclick = () => this.openSession(Number(b.dataset.open))));
        el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => this.removeSession(Number(b.dataset.del), app)));
      } catch (err) {
        el.innerHTML = `<p class="text-xs text-red-500">${UI.esc(err.message)}</p>`;
      }
    },

    async openSession(id) {
      const scroll = document.getElementById('chat-scroll');
      scroll.innerHTML = UI.loading('Loading conversation…');
      try {
        const session = await Api.chatSession(id);
        this._session = id;
        document.querySelectorAll('[data-session]').forEach((s) => s.classList.toggle('bg-brand-50', Number(s.dataset.session) === id));
        document.querySelectorAll('[data-session]').forEach((s) => s.classList.toggle('dark:bg-brand-900/30', Number(s.dataset.session) === id));
        scroll.innerHTML = '';
        const docMode = (session.document_ids || []).length > 0;
        (session.messages || []).forEach((m) => this.appendMessage(m.role, m.content, m.citations || [], m.used_context, false, docMode));
        this.scrollDown();
      } catch (err) {
        scroll.innerHTML = UI.error(err.message);
      }
    },

    async removeSession(id, app) {
      const ok = await UI.confirm('Delete this conversation?', { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteChatSession(id);
        if (this._session === id) this._session = null;
        UI.toast('Conversation deleted.', 'success');
        this.loadSessions(app);
      } catch (err) { app.handleError(err); }
    },

    async send(app) {
      const input = document.getElementById('chat-input');
      let question = input.value.trim();
      const attachments = this._attachments || [];
      if (!question && !attachments.length) return;
      if (attachments.length) {
        const names = attachments.map(f => f.name).join(', ');
        question = (question ? question + "\n\n" : "") + "I attached these files to this chat: " + names + ". Please tell me what you can infer from the filenames. (The files are not added to My Documents.)";
        UI.toast('Attachment names added. File contents are not yet sent to the AI.', 'warning', 6000);
        this._attachments = [];
        document.getElementById('chat-attachment').value = '';
        document.getElementById('chat-attach').title = 'Attach image or document';
      }
      const docIds = app.checkedValues(document.getElementById('chat-docs'), 'chat-doc');

      input.value = '';
      input.style.height = 'auto';
      const scroll = document.getElementById('chat-scroll');
      if (scroll.querySelector('.text-center')) scroll.innerHTML = '';
      this.appendMessage('user', question);
      const pending = this.appendMessage('assistant', '', [], true, true);
      this.scrollDown();

      const sendBtn = document.getElementById('chat-send');
      sendBtn.disabled = true;
      try {
        const res = await Api.ask({ question, document_ids: docIds, session_id: this._session });
        this._session = res.session_id;
        pending.remove();
        this.appendMessage('assistant', res.answer, res.citations, res.found_in_document, false, docIds.length > 0);
        this.loadSessions(app);
      } catch (err) {
        pending.remove();
        if (err.isAiNotConfigured) {
          this.appendMessage('assistant', 'AI is not configured. Add GROQ_API_KEY to the .env file and restart the server.', [], null, false, false);
        } else {
          this.appendMessage('assistant', `Error: ${err.message}`, [], null, false, false);
        }
        app.handleError(err);
      } finally {
        sendBtn.disabled = false;
        this.scrollDown();
      }
    },

    scrollDown() {
      const scroll = document.getElementById('chat-scroll');
      if (scroll) scroll.scrollTop = scroll.scrollHeight;
    },

    appendMessage(role, content, citations, found, loading = false, docMode = true) {
      const scroll = document.getElementById('chat-scroll');
      const wrap = document.createElement('div');
      const isUser = role === 'user';
      wrap.className = `flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`;

      const avatar = isUser
        ? `<span class="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white">You</span>`
        : `<span class="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-200">${UI.icon('chat', 'h-4 w-4')}</span>`;

      let bodyHtml;
      if (loading) {
        bodyHtml = `<span class="spinner text-brand-500"></span> <span class="text-slate-400">Thinking…</span>`;
      } else if (isUser) {
        bodyHtml = `<p class="whitespace-pre-wrap">${UI.esc(content)}</p>`;
      } else {
        const badge = found === true
          ? `<p class="mb-2 inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">Grounded in PDF</p>`
          : (found === false && docMode
            ? `<p class="mb-2 flex items-center gap-1.5 rounded-lg bg-amber-50 px-2.5 py-1.5 text-xs text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">${UI.icon('quiz', 'h-3.5 w-3.5')} Answered from general AI knowledge — not in selected PDFs</p>`
            : (found === false
              ? `<p class="mb-2 inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300">AI Assistant</p>`
              : ''));
        const cites = (citations && citations.length)
          ? `<div class="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 dark:border-slate-800">
              <p class="text-xs font-semibold text-slate-400">Sources</p>
              ${citations.map((c) => `
                <div class="rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs dark:bg-slate-800/60">
                  <p class="font-medium text-slate-600 dark:text-slate-300">${UI.esc(c.document_name)} · page ${c.page} <span class="text-slate-400">(${Math.round((c.score || 0) * 100)}%)</span></p>
                  <p class="mt-0.5 line-clamp-2 text-slate-400">${UI.esc(c.snippet)}</p>
                </div>`).join('')}
            </div>`
          : '';
        const copyBtn = `<div class="mt-2 flex justify-end"><button type="button" class="chat-copy rounded px-2 py-0.5 text-[11px] text-slate-400 hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-700 dark:hover:text-slate-200">Copy</button></div>`;
        bodyHtml = `${badge}<div class="prose-study">${UI.markdown(content)}</div>${cites}${copyBtn}`;
      }

      wrap.innerHTML = `${avatar}<div class="max-w-[85%] rounded-2xl ${isUser ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'} px-4 py-2.5 text-sm">${bodyHtml}</div>`;
      scroll.appendChild(wrap);
      if (!isUser && !loading) {
        UI.renderMermaid(wrap);
        const cb = wrap.querySelector('.chat-copy');
        if (cb) {
          cb.onclick = () => {
            if (navigator.clipboard && navigator.clipboard.writeText) {
              navigator.clipboard.writeText(content || '').then(() => UI.toast('Copied to clipboard.', 'success')).catch(() => {});
            }
          };
        }
      }
      return wrap;
    },
  };
})();
