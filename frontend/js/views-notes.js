/* AI Notes generator - chapter/short/detailed/definitions/etc from real PDF content */
(function () {
  'use strict';

  const NOTE_TYPES = [
    ['chapter', 'Complete chapter notes'],
    ['short', 'Short notes'],
    ['detailed', 'Detailed notes'],
    ['definitions', 'Important definitions'],
    ['key_points', 'Key points'],
    ['pros_cons', 'Advantages & disadvantages'],
    ['examples', 'Examples'],
    ['exam_answers', 'Exam-oriented answers'],
    ['topic_summary', 'Topic-wise summary'],
  ];

  window.ViewsNotes = {
    async render(el, app) {
      const docs = app.readyDocuments();
      el.innerHTML = `
        <div class="fade-enter grid gap-4 lg:grid-cols-[380px_1fr]">
          <div class="card h-fit p-5">
            <h3 class="mb-3 text-sm font-semibold">Generate notes</h3>
            <div class="space-y-3">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Source documents (optional if topic given)</label>
                <div id="note-docs">${app.documentCheckboxes(docs, 'note-doc', docs.map((d) => d.id))}</div>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Note type</label>
                <select id="note-type" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                  ${NOTE_TYPES.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
                </select>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Explanation style</label>
                <select id="note-style" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                  <option value="simple">Simple English</option>
                  <option value="medium" selected>Medium detail</option>
                  <option value="detailed">Detailed explanation</option>
                </select>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Topic / prompt</label>
                <input id="note-topic" type="text" placeholder="e.g. Photosynthesis, Dynamic programming" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>
              <button id="note-gen" class="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60">Generate notes</button>
              <p id="note-msg" class="text-xs text-slate-400"></p>
            </div>
          </div>

          <div>
            <div class="mb-3 flex items-center justify-between">
              <h3 class="text-sm font-semibold">Saved notes</h3>
              <button id="note-refresh" class="rounded-lg px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Refresh</button>
            </div>
            <div id="note-list">${UI.loading('Loading notes…')}</div>
          </div>
        </div>`;

      document.getElementById('note-gen').onclick = () => this.generate(app);
      document.getElementById('note-refresh').onclick = () => this.loadList(app);
      await this.loadList(app);
    },

    async generate(app) {
      const btn = document.getElementById('note-gen');
      const msg = document.getElementById('note-msg');
      const docIds = app.checkedValues(document.getElementById('note-docs'), 'note-doc');
      const topic = document.getElementById('note-topic').value.trim() || null;
      if (!docIds.length && !topic) { UI.toast('Select a document or enter a topic.', 'warning'); return; }

      const payload = {
        document_ids: docIds,
        note_type: document.getElementById('note-type').value,
        style: document.getElementById('note-style').value,
        topic,
      };
      btn.disabled = true;
      btn.textContent = 'Generating…';
      msg.textContent = docIds.length
        ? 'The AI is reading your documents and drafting notes. This can take a moment.'
        : 'The AI is drafting custom notes for your topic.';
      try {
        const note = await Api.generateNote(payload);
        UI.toast('Notes generated.', 'success');
        msg.textContent = '';
        await this.loadList(app);
        this.view(note.id, app);
      } catch (err) {
        msg.textContent = '';
        app.handleError(err);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Generate notes';
      }
    },

    async loadList(app) {
      const el = document.getElementById('note-list');
      if (!el) return;
      try {
        const notes = await Api.listNotes();
        if (!notes.length) {
          el.innerHTML = UI.empty({ icon: 'notes', title: 'No notes yet', message: 'Generate chapter notes, definitions, key points and more from your PDFs.' });
          return;
        }
        el.innerHTML = `<div class="space-y-3">${notes.map((n) => `
          <div class="card p-4">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0">
                <p class="truncate text-sm font-semibold">${UI.esc(n.title)}</p>
                <p class="mt-0.5 text-xs text-slate-400">${UI.esc(n.note_type.replace('_', ' '))} · ${UI.esc(n.style)}${n.topic ? ' · ' + UI.esc(n.topic) : ''} · ${UI.formatDate(n.created_at)}</p>
              </div>
              <div class="flex flex-none gap-1">
                <button data-view="${n.id}" class="rounded-lg px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Open</button>
                <button data-del="${n.id}" class="rounded-lg px-2 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40">Delete</button>
              </div>
            </div>
            ${n.page_references && n.page_references.length ? `<div class="mt-2 flex flex-wrap gap-1">${n.page_references.slice(0, 12).map((p) => `<span class="tag bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">p.${p}</span>`).join('')}</div>` : ''}
          </div>`).join('')}</div>`;

        el.querySelectorAll('[data-view]').forEach((b) => (b.onclick = () => this.view(Number(b.dataset.view), app)));
        el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => this.remove(Number(b.dataset.del), app)));
      } catch (err) {
        el.innerHTML = UI.error(err.message);
      }
    },

    async view(noteId, app) {
      const root = UI.modal({ title: 'Note', size: 'xl', body: UI.loading('Loading note…'), actions: [{ label: 'Close' }] });
      const body = root.querySelector('[data-modal-actions]').previousElementSibling;
      try {
        const n = await Api.getNote(noteId);
        root.querySelector('h3').textContent = n.title;
        const sectionsHtml = (n.sections && n.sections.length)
          ? n.sections.map((s) => `
              <div class="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <div class="mb-1.5 flex items-center justify-between gap-2">
                  <h4 class="text-sm font-semibold">${UI.esc(s.heading)}</h4>
                  ${s.page_references && s.page_references.length ? `<span class="text-xs text-slate-400">${s.page_references.map((p) => 'p.' + p).join(', ')}</span>` : ''}
                </div>
                <div class="prose-study text-sm">${UI.markdown(s.content)}</div>
              </div>`).join('')
          : `<div class="prose-study">${UI.markdown(n.content)}</div>`;
        body.innerHTML = `
          <div class="mb-3 flex flex-wrap gap-2 text-xs">
            <span class="tag bg-brand-100 text-brand-700 dark:bg-brand-900/40 dark:text-brand-300">${UI.esc(n.note_type.replace('_', ' '))}</span>
            <span class="tag bg-slate-100 dark:bg-slate-800">${UI.esc(n.style)}</span>
            ${!n.document_id ? `<span class="tag bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300">General AI</span>` : ''}
            ${n.page_references && n.page_references.length ? `<span class="tag bg-slate-100 dark:bg-slate-800">${n.page_references.length} source pages</span>` : ''}
          </div>
          <div class="space-y-3">${sectionsHtml}</div>`;
        UI.renderMermaid(body);
      } catch (err) {
        body.innerHTML = UI.error(err.message);
      }
    },

    async remove(noteId, app) {
      const ok = await UI.confirm('Delete this note?', { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteNote(noteId);
        UI.toast('Note deleted.', 'success');
        this.loadList(app);
      } catch (err) { app.handleError(err); }
    },
  };
})();
