/* Syllabus Matcher - semantic coverage analysis of study material vs syllabus */
(function () {
  'use strict';

  const STATUS_META = {
    covered: { label: 'Covered', cls: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300', dot: 'bg-emerald-500' },
    partially_covered: { label: 'Partial', cls: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300', dot: 'bg-amber-500' },
    missing: { label: 'Missing', cls: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300', dot: 'bg-red-500' },
  };

  window.ViewsSyllabus = {
    async render(el, app) {
      const materials = app.readyDocuments(['material']);
      const syllabi = app.readyDocuments(['syllabus']);
      el.innerHTML = `
        <div class="fade-enter space-y-4">
          <div class="card p-5">
            <h3 class="mb-3 text-sm font-semibold">Compare study material against a syllabus</h3>
            <div class="grid gap-3 sm:grid-cols-2">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Study material</label>
                <select id="syl-material" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                  ${materials.length ? materials.map((d) => `<option value="${d.id}">${UI.esc(d.title || d.original_filename)}</option>`).join('') : '<option value="" disabled selected>No material documents — upload one first</option>'}
                </select>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Syllabus document</label>
                <select id="syl-syllabus" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                  ${syllabi.length ? syllabi.map((d) => `<option value="${d.id}">${UI.esc(d.title || d.original_filename)}</option>`).join('') : '<option value="" disabled selected>No syllabus documents — upload one (set type "Syllabus")</option>'}
                </select>
              </div>
            </div>
            <button id="syl-run" class="mt-3 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60">Analyse coverage</button>
            <p class="mt-2 text-xs text-slate-400">Matching uses sentence-embedding similarity, not keyword matching.</p>
          </div>

          <div id="syl-result"></div>

          <div>
            <h3 class="mb-3 text-sm font-semibold">Past analyses</h3>
            <div id="syl-list">${UI.loading()}</div>
          </div>
        </div>`;

      document.getElementById('syl-run').onclick = () => this.run(app);
      await this.loadList(app);
    },

    async run(app) {
      const materialId = Number(document.getElementById('syl-material').value);
      const syllabusId = Number(document.getElementById('syl-syllabus').value);
      const resultEl = document.getElementById('syl-result');
      if (!materialId || !syllabusId) { UI.toast('Select both a material and a syllabus document.', 'warning'); return; }
      if (materialId === syllabusId) { UI.toast('Please pick two different documents.', 'warning'); return; }

      const btn = document.getElementById('syl-run');
      btn.disabled = true;
      btn.textContent = 'Analysing…';
      resultEl.innerHTML = UI.loading('Comparing documents with embeddings…');
      try {
        const analysis = await Api.matchSyllabus({ material_document_id: materialId, syllabus_document_id: syllabusId });
        this.showResult(analysis);
        await this.loadList(app);
      } catch (err) {
        resultEl.innerHTML = UI.error(err.message);
        app.handleError(err);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Analyse coverage';
      }
    },

    showResult(analysis) {
      const el = document.getElementById('syl-result');
      const counts = analysis.result.counts || {};
      const topics = analysis.result.topics || [];
      const cov = analysis.coverage_percentage;

      el.innerHTML = `
        <div class="card p-5">
          <div class="flex flex-wrap items-center gap-5">
            <div class="relative flex h-24 w-24 items-center justify-center">
              <svg class="h-24 w-24 -rotate-90" viewBox="0 0 36 36">
                <circle cx="18" cy="18" r="15.9" fill="none" stroke="currentColor" class="text-slate-200 dark:text-slate-800" stroke-width="3.4"></circle>
                <circle cx="18" cy="18" r="15.9" fill="none" stroke="#10b981" stroke-width="3.4" stroke-linecap="round" stroke-dasharray="${cov} ${100 - cov}" pathLength="100"></circle>
              </svg>
              <span class="absolute text-lg font-bold">${cov}%</span>
            </div>
            <div class="grid flex-1 grid-cols-3 gap-3 text-center">
              <div><p class="text-2xl font-bold text-emerald-500">${counts.covered || 0}</p><p class="text-xs text-slate-400">Covered</p></div>
              <div><p class="text-2xl font-bold text-amber-500">${counts.partially_covered || 0}</p><p class="text-xs text-slate-400">Partial</p></div>
              <div><p class="text-2xl font-bold text-red-500">${counts.missing || 0}</p><p class="text-xs text-slate-400">Missing</p></div>
            </div>
          </div>
        </div>

        ${analysis.suggestions && analysis.suggestions.length ? `
        <div class="card mt-4 p-5">
          <h3 class="mb-2 text-sm font-semibold">Suggestions for additional study</h3>
          <ul class="list-disc space-y-1 pl-5 text-sm text-slate-500 dark:text-slate-400">${analysis.suggestions.map((s) => `<li>${UI.esc(s)}</li>`).join('')}</ul>
        </div>` : ''}

        <div class="card mt-4 p-5">
          <h3 class="mb-3 text-sm font-semibold">Topic-wise coverage</h3>
          <div class="space-y-1.5">${topics.map((t) => {
            const meta = STATUS_META[t.status] || STATUS_META.missing;
            return `<div class="flex items-center gap-3 rounded-lg border border-slate-100 px-3 py-2 text-sm dark:border-slate-800">
              <span class="h-2 w-2 flex-none rounded-full ${meta.dot}"></span>
              <span class="min-w-0 flex-1 truncate">${UI.esc(t.topic)}</span>
              <span class="hidden text-xs text-slate-400 sm:block">${Math.round((t.similarity || 0) * 100)}% match</span>
              ${t.matched_pages && t.matched_pages.length ? `<span class="hidden text-xs text-slate-400 md:block">p.${t.matched_pages.slice(0, 5).join(', ')}</span>` : ''}
              <span class="tag ${meta.cls}">${meta.label}</span>
            </div>`;
          }).join('')}</div>
        </div>`;
    },

    async loadList(app) {
      const el = document.getElementById('syl-list');
      if (!el) return;
      try {
        const items = await Api.listSyllabusAnalyses();
        if (!items.length) { el.innerHTML = UI.empty({ icon: 'syllabus', title: 'No analyses yet', message: 'Run a coverage analysis to see which syllabus topics your material covers.' }); return; }
        el.innerHTML = `<div class="space-y-3">${items.map((a) => `
          <div class="card flex items-center justify-between gap-3 p-4">
            <div class="min-w-0">
              <p class="truncate text-sm font-semibold">${UI.esc(a.result.material ? a.result.material.name : 'Material')} vs ${UI.esc(a.result.syllabus ? a.result.syllabus.name : 'Syllabus')}</p>
              <p class="mt-0.5 text-xs text-slate-400">${a.result.counts.covered} covered · ${a.result.counts.partially_covered} partial · ${a.result.counts.missing} missing · ${UI.formatDate(a.created_at)}</p>
            </div>
            <span class="tag ${a.coverage_percentage >= 70 ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300' : a.coverage_percentage >= 40 ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300' : 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300'}">${a.coverage_percentage}%</span>
            <button data-view="${a.id}" class="flex-none rounded-lg px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">View</button>
          </div>`).join('')}</div>`;
        el.querySelectorAll('[data-view]').forEach((b) => (b.onclick = () => {
          const a = items.find((x) => x.id === Number(b.dataset.view));
          if (a) { this.showResult(a); document.getElementById('syl-result').scrollIntoView({ behavior: 'smooth', block: 'start' }); }
        }));
      } catch (err) {
        el.innerHTML = `<p class="text-xs text-red-500">${UI.esc(err.message)}</p>`;
      }
    },
  };
})();
