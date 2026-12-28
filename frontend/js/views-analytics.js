/* Learning Analytics - deeper progress & performance metrics from real data */
(function () {
  'use strict';

  function metric(label, value, sub = '') {
    return `<div class="card p-4"><p class="text-xs font-medium uppercase tracking-wide text-slate-400">${UI.esc(label)}</p>
      <p class="mt-1 text-2xl font-bold">${UI.esc(value)}</p>${sub ? `<p class="text-xs text-slate-400">${UI.esc(sub)}</p>` : ''}</div>`;
  }

  window.ViewsAnalytics = {
    async render(el, app) {
      el.innerHTML = `<div class="space-y-6 fade-enter">
        <div id="an-metrics" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">${UI.skeletonCards(8, 'h-24')}</div>
        <div class="grid gap-4 lg:grid-cols-2">
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Score history</h3><div id="an-scores">${UI.loading()}</div></div>
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Documents by status</h3><div id="an-docs">${UI.loading()}</div></div>
        </div>
        <div class="grid gap-4 lg:grid-cols-2">
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Weak topics</h3><div id="an-weak">${UI.loading()}</div></div>
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Strong topics</h3><div id="an-strong">${UI.loading()}</div></div>
        </div>
        <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Study statistics</h3><div id="an-table">${UI.loading()}</div></div>
      </div>`;

      let data, fc;
      try {
        [data, fc] = await Promise.all([Api.dashboard(), Api.flashcardStats()]);
      } catch (err) { el.innerHTML = UI.error(err.message); return; }

      const s = data.stats;
      document.getElementById('an-metrics').innerHTML = [
        metric('Study streak', `${s.study_streak_days} days`, 'consecutive active days'),
        metric('Learning progress', `${s.learning_progress}%`, 'overall completion'),
        metric('Avg quiz score', `${s.average_quiz_score}%`, `best ${s.best_quiz_score}%`),
        metric('Quizzes attempted', s.total_quiz_attempts, `${s.total_quizzes} created`),
        metric('Documents', s.total_documents, `${s.ready_documents} ready`),
        metric('Chunks indexed', s.total_chunks, `${s.total_pages} pages`),
        metric('Flashcards', s.total_flashcards, `${fc.learned} learned · ${fc.difficult} difficult`),
        metric('Notes & diagrams', s.total_notes + s.total_visualizations, `${s.total_notes} notes · ${s.total_visualizations} diagrams`),
      ].join('');

      const scoreEl = document.getElementById('an-scores');
      try { Charts.renderLine(scoreEl, data.score_history, { height: 260 }); } catch (e) { scoreEl.innerHTML = UI.error(e.message); }

      const docsEl = document.getElementById('an-docs');
      const statusColors = { ready: 'bg-emerald-500', processing: 'bg-amber-500', pending: 'bg-slate-400', failed: 'bg-red-500' };
      const total = Object.values(data.documents_by_status).reduce((a, b) => a + b, 0);
      if (!total) { docsEl.innerHTML = `<p class="py-10 text-center text-sm text-slate-400">No documents yet.</p>`; }
      else {
        docsEl.innerHTML = `<div class="space-y-3">${Object.entries(data.documents_by_status).map(([status, count]) => `
          <div>
            <div class="mb-1 flex justify-between text-xs"><span class="capitalize text-slate-500 dark:text-slate-400">${status}</span><span class="font-medium">${count}</span></div>
            <div class="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800"><div class="h-full rounded-full ${statusColors[status] || 'bg-slate-400'}" style="width:${Math.round((count / total) * 100)}%"></div></div>
          </div>`).join('')}</div>`;
      }

      const weakEl = document.getElementById('an-weak');
      if (!data.weak_topics.length) weakEl.innerHTML = `<p class="py-10 text-center text-sm text-slate-400">No weak topics detected. Take a quiz to find gaps.</p>`;
      else weakEl.innerHTML = `<div class="space-y-2">${data.weak_topics.map((t) => `
        <div class="flex items-center gap-3">
          <span class="min-w-0 flex-1 truncate text-sm">${UI.esc(t.topic)}</span>
          <span class="text-xs text-slate-400">${t.attempts} q</span>
          <span class="tag bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300">${t.accuracy}%</span>
        </div>`).join('')}</div>`;

      const strongEl = document.getElementById('an-strong');
      if (!data.strong_topics.length) strongEl.innerHTML = `<p class="py-10 text-center text-sm text-slate-400">No strong topics yet. Keep practising!</p>`;
      else strongEl.innerHTML = `<div class="space-y-2">${data.strong_topics.map((t) => `
        <div class="flex items-center gap-3">
          <span class="min-w-0 flex-1 truncate text-sm">${UI.esc(t.topic)}</span>
          <span class="text-xs text-slate-400">${t.attempts} q</span>
          <span class="tag bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">${t.accuracy}%</span>
        </div>`).join('')}</div>`;

      const rows = [
        ['Total documents', s.total_documents],
        ['Ready documents', s.ready_documents],
        ['Pages extracted', s.total_pages],
        ['Vector chunks', s.total_chunks],
        ['Notes generated', s.total_notes],
        ['Quizzes created', s.total_quizzes],
        ['Quiz attempts', s.total_quiz_attempts],
        ['Best score', `${s.best_quiz_score}%`],
        ['Flashcards', s.total_flashcards],
        ['Cards mastered', s.learned_flashcards],
        ['Diagrams', s.total_visualizations],
        ['Knowledge graphs', s.total_knowledge_graphs],
        ['Syllabus analyses', s.total_syllabus_analyses],
        ['Study streak', `${s.study_streak_days} days`],
      ];
      document.getElementById('an-table').innerHTML = `<div class="grid gap-x-6 gap-y-2 sm:grid-cols-2">${rows.map(([l, v]) => `
        <div class="flex justify-between border-b border-slate-100 py-1.5 text-sm dark:border-slate-800"><span class="text-slate-400">${UI.esc(l)}</span><span class="font-medium">${UI.esc(v)}</span></div>`).join('')}</div>`;
    },
  };
})();
