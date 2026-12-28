/* My Documents - upload, live processing progress, preview, manage */
(function () {
  'use strict';

  const POLL_INTERVAL = 1200;

  window.ViewsDocuments = {
    _polls: new Map(),

    async render(el, app) {
      el.innerHTML = `
        <div class="space-y-6 fade-enter">
          <div class="card border-2 border-dashed border-slate-300 p-6 text-center transition hover:border-brand-400 dark:border-slate-700" id="dropzone">
            <input type="file" id="file-input" accept="application/pdf,.pdf" multiple class="hidden" />
            <div class="flex flex-col items-center gap-2">
              <div class="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-100 text-brand-600 dark:bg-brand-900/40 dark:text-brand-300">${UI.icon('documents', 'h-6 w-6')}</div>
              <p class="text-sm font-medium">Drop PDF files here or <button id="browse-btn" class="text-brand-600 underline dark:text-brand-400">browse</button></p>
              <p class="text-xs text-slate-400">Max ${app.system ? app.system.max_upload_mb : 100} MB per file · text and scanned PDFs supported (OCR)</p>
            </div>
            <div class="mt-4 flex flex-wrap items-center justify-center gap-2">
              <label class="text-xs text-slate-500 dark:text-slate-400">Type:</label>
              <select id="doc-kind" class="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800">
                <option value="material">Study material</option>
                <option value="syllabus">Syllabus / outline</option>
              </select>
            </div>
          </div>

          <div id="upload-queue" class="space-y-3"></div>

          <div>
            <div class="mb-3 flex items-center justify-between">
              <h3 class="text-sm font-semibold">Your documents</h3>
              <button id="refresh-docs" class="rounded-lg px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Refresh</button>
            </div>
            <div id="doc-list">${UI.loading('Loading documents…')}</div>
          </div>
        </div>`;

      this.bindUpload(app, el);
      document.getElementById('refresh-docs').onclick = () => this.loadList(app);
      await this.loadList(app);
    },

    bindUpload(app, el) {
      const zone = document.getElementById('dropzone');
      const input = document.getElementById('file-input');
      document.getElementById('browse-btn').onclick = (e) => { e.stopPropagation(); input.click(); };
      zone.onclick = () => input.click();
      input.onchange = () => { this.handleFiles(Array.from(input.files), app); input.value = ''; };

      ['dragenter', 'dragover'].forEach((evt) => zone.addEventListener(evt, (e) => {
        e.preventDefault(); zone.classList.add('border-brand-500', 'bg-brand-50', 'dark:bg-brand-900/20');
      }));
      ['dragleave', 'drop'].forEach((evt) => zone.addEventListener(evt, (e) => {
        e.preventDefault(); zone.classList.remove('border-brand-500', 'bg-brand-50', 'dark:bg-brand-900/20');
      }));
      zone.addEventListener('drop', (e) => this.handleFiles(Array.from(e.dataTransfer.files), app));
    },

    async handleFiles(files, app) {
      if (!files.length) return;
      const kind = document.getElementById('doc-kind').value;
      for (const file of files) {
        if (!/\.pdf$/i.test(file.name)) { UI.toast(`"${file.name}" is not a PDF.`, 'error'); continue; }
        await this.uploadOne(file, kind, app);
      }
    },

    async uploadOne(file, kind, app) {
      const id = `up-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      const queue = document.getElementById('upload-queue');
      const row = document.createElement('div');
      row.id = id;
      row.className = 'card p-4';
      row.innerHTML = `
        <div class="flex items-center justify-between gap-3">
          <p class="truncate text-sm font-medium">${UI.esc(file.name)}</p>
          <span class="text-xs text-slate-400" data-phase>Uploading…</span>
        </div>
        <div class="mt-2" data-bar>${UI.progressBar(0)}</div>`;
      queue.prepend(row);

      const bar = row.querySelector('[data-bar]');
      const phase = row.querySelector('[data-phase]');

      try {
        const doc = await Api.uploadDocument(file, kind, (pct) => {
          bar.innerHTML = UI.progressBar(pct);
          phase.textContent = `Uploading ${pct}%`;
        });
        phase.textContent = 'Processing…';
        await app.refreshDocuments();
        this.pollDocument(doc.id, row, bar, phase, app);
      } catch (err) {
        phase.textContent = 'Failed';
        bar.innerHTML = UI.progressBar(100, 'bg-red-500');
        row.insertAdjacentHTML('beforeend', `<p class="mt-2 text-xs text-red-500">${UI.esc(err.message)}</p>`);
        UI.toast(`${file.name}: ${err.message}`, 'error', 6000);
        app.handleError(err);
      }
    },

    pollDocument(docId, row, bar, phase, app) {
      const existing = this._polls.get(docId);
      if (existing) clearInterval(existing);
      const timer = setInterval(async () => {
        try {
          const status = await Api.documentStatus(docId);
          bar.innerHTML = UI.progressBar(status.progress, status.status === 'failed' ? 'bg-red-500' : 'bg-brand-600');
          phase.textContent = `${status.stage} · ${status.progress}%`;
          if (status.status === 'ready' || status.status === 'failed') {
            clearInterval(timer);
            this._polls.delete(docId);
            if (status.status === 'ready') {
              phase.textContent = `Ready · ${status.page_count}p · ${status.chunk_count} chunks`;
              UI.toast(`${status.original_filename} processed (${status.page_count} pages).`, 'success');
            } else {
              phase.textContent = 'Failed';
              row.insertAdjacentHTML('beforeend', `<p class="mt-2 text-xs text-red-500">${UI.esc(status.error_message || 'Processing failed')}</p>`);
              UI.toast(`${status.original_filename}: processing failed.`, 'error', 6000);
            }
            await app.refreshDocuments();
            this.loadList(app);
            setTimeout(() => row.remove(), status.status === 'ready' ? 2500 : 12000);
          }
        } catch (err) {
          clearInterval(timer);
          this._polls.delete(docId);
        }
      }, POLL_INTERVAL);
      this._polls.set(docId, timer);
    },

    async loadList(app) {
      const listEl = document.getElementById('doc-list');
      if (!listEl) return;
      await app.refreshDocuments();
      const documents = app.documents || [];
      if (!documents.length) {
        listEl.innerHTML = UI.empty({ icon: 'documents', title: 'No documents yet', message: 'Upload a PDF above to unlock chat, notes, quizzes, flashcards and diagrams.' });
        return;
      }

      listEl.innerHTML = `<div class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">${documents.map((d) => `
        <div class="card p-4" data-doc="${d.id}">
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="truncate text-sm font-semibold" title="${UI.esc(d.title || d.original_filename)}">${UI.esc(d.title || d.original_filename)}</p>
              <p class="mt-0.5 truncate text-xs text-slate-400">${UI.esc(d.original_filename)}</p>
            </div>
            <span class="tag ${UI.statusColor(d.status)}">${d.status}</span>
          </div>
          <div class="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span>${d.page_count} pages</span>
            <span>${d.chunk_count} chunks</span>
            <span>${UI.formatBytes(d.file_size)}</span>
            <span>${d.ocr_page_count ? `OCR ${d.ocr_page_count}p` : (d.extraction_method || '')}</span>
          </div>
          ${d.status === 'processing' || d.status === 'pending' ? `<div class="mt-3">${UI.progressBar(d.progress)}<p class="mt-1 text-xs text-slate-400">${UI.esc(d.stage)} · ${d.progress}%</p></div>` : ''}
          ${d.status === 'failed' ? `<p class="mt-3 rounded-lg bg-red-50 px-2.5 py-1.5 text-xs text-red-600 dark:bg-red-950/50 dark:text-red-400">${UI.esc(d.error_message || 'Processing failed')}</p>` : ''}
          <div class="mt-3 flex flex-wrap gap-1.5">
            <span class="tag bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">${d.doc_kind}</span>
            <span class="ml-auto text-xs text-slate-400">${UI.formatDate(d.created_at)}</span>
          </div>
          <div class="mt-3 flex gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
            <button data-action="preview" class="flex-1 rounded-lg px-2 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Preview text</button>
            <button data-action="reprocess" class="flex-1 rounded-lg px-2 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Reprocess</button>
            <button data-action="delete" class="rounded-lg px-2 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40">Delete</button>
          </div>
        </div>`).join('')}</div>`;

      listEl.querySelectorAll('[data-action]').forEach((btn) => {
        btn.onclick = () => {
          const docId = Number(btn.closest('[data-doc]').dataset.doc);
          const action = btn.dataset.action;
          if (action === 'preview') this.preview(docId);
          else if (action === 'reprocess') this.reprocess(docId, app);
          else if (action === 'delete') this.remove(docId, app);
        };
      });
    },

    async preview(docId) {
      const root = UI.modal({ title: 'Extracted text', size: 'xl', body: UI.loading('Loading pages…') });
      try {
        const doc = await Api.getDocument(docId, true);
        const pages = doc.pages || [];
        const body = root.querySelector('[data-modal-actions]').previousElementSibling;
        body.innerHTML = `
          <div class="mb-3 flex flex-wrap gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span class="tag bg-slate-100 dark:bg-slate-800">${doc.page_count} pages</span>
            <span class="tag bg-slate-100 dark:bg-slate-800">${doc.char_count.toLocaleString()} chars</span>
            <span class="tag bg-slate-100 dark:bg-slate-800">${doc.chunk_count} chunks</span>
            <span class="tag bg-slate-100 dark:bg-slate-800">method: ${UI.esc(doc.extraction_method || 'n/a')}</span>
            ${doc.ocr_page_count ? `<span class="tag bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300">${doc.ocr_page_count} OCR pages</span>` : ''}
          </div>
          <div class="space-y-3">${pages.map((p) => `
            <div class="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
              <div class="mb-1.5 flex items-center gap-2">
                <span class="tag bg-brand-100 text-brand-700 dark:bg-brand-900/40 dark:text-brand-300">Page ${p.page_number}</span>
                <span class="text-xs text-slate-400">${p.char_count} chars</span>
                ${p.ocr_used ? '<span class="tag bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300">OCR</span>' : ''}
              </div>
              <p class="whitespace-pre-wrap text-sm leading-relaxed text-slate-600 dark:text-slate-300">${UI.esc(p.text) || '<em class="text-slate-400">No text on this page.</em>'}</p>
            </div>`).join('') || '<p class="text-sm text-slate-400">No pages extracted.</p>'}</div>`;
      } catch (err) {
        root.querySelector('div.p-5').innerHTML = UI.error(err.message);
      }
    },

    async reprocess(docId, app) {
      try {
        await Api.reprocessDocument(docId);
        UI.toast('Reprocessing started.', 'info');
        await this.loadList(app);
      } catch (err) { app.handleError(err); }
    },

    async remove(docId, app) {
      const doc = (app.documents || []).find((d) => d.id === docId);
      const ok = await UI.confirm(`Delete "${doc ? doc.title || doc.original_filename : 'this document'}"? This removes its text, chunks and vectors.`, { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteDocument(docId);
        UI.toast('Document deleted.', 'success');
        await this.loadList(app);
      } catch (err) { app.handleError(err); }
    },
  };
})();
