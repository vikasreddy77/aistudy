/* Dashboard view - real statistics from /api/dashboard */
(function () {
  'use strict';

  function statCard(label, value, sub, icon, color) {
    return `<div class="card p-4">
      <div class="flex items-start justify-between">
        <div>
          <p class="text-xs font-medium uppercase tracking-wide text-slate-400">${UI.esc(label)}</p>
          <p class="mt-1.5 text-2xl font-bold">${UI.esc(value)}</p>
          ${sub ? `<p class="mt-0.5 text-xs text-slate-400">${UI.esc(sub)}</p>` : ''}
        </div>
        <div class="flex h-10 w-10 items-center justify-center rounded-xl ${color}">${UI.icon(icon, 'h-5 w-5')}</div>
      </div>
    </div>`;
  }

  const ACTIVITY_LABELS = {
    account_created: 'Account', login: 'Sign in', document_uploaded: 'Upload',
    document_processed: 'Processing', document_deleted: 'Delete', chat: 'Chat',
    note_generated: 'Notes', quiz_generated: 'Quiz', quiz_attempted: 'Quiz result',
    flashcards_generated: 'Flashcards', visualization_generated: 'Diagram',
    knowledge_graph_generated: 'Graph', syllabus_matched: 'Syllabus',
  };

  window.ViewsDashboard = {
    async render(el, app) {
      el.innerHTML = `<div class="space-y-6 fade-enter">
        <div id="stats" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">${UI.skeletonCards(8, 'h-24')}</div>
        <div class="grid gap-4 lg:grid-cols-3">
          <div class="card p-5 lg:col-span-2"><h3 class="mb-3 text-sm font-semibold">Quiz score history</h3><div id="score-chart">${UI.loading('Loading chart…')}</div></div>
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Learning progress</h3><div id="progress-panel">${UI.loading()}</div></div>
        </div>
        <div class="grid gap-4 lg:grid-cols-2">
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Topic performance</h3><div id="topic-chart">${UI.loading()}</div></div>
          <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">Recent activity</h3><div id="recent">${UI.loading()}</div></div>
        </div>
      </div>`;

      let data;
      try {
        data = await Api.dashboard();
      } catch (err) {
        el.innerHTML = UI.error(err.message);
        return;
      }

      const s = data.stats;
      document.getElementById('stats').innerHTML = [
        statCard('Documents', s.total_documents, `${s.ready_documents} ready · ${s.total_pages} pages`, 'documents', 'bg-brand-100 text-brand-600 dark:bg-brand-900/40 dark:text-brand-300'),
        statCard('Notes', s.total_notes, 'AI generated', 'notes', 'bg-sky-100 text-sky-600 dark:bg-sky-900/40 dark:text-sky-300'),
        statCard('Quizzes taken', s.total_quiz_attempts, `avg ${s.average_quiz_score}% · best ${s.best_quiz_score}%`, 'quiz', 'bg-purple-100 text-purple-600 dark:bg-purple-900/40 dark:text-purple-300'),
        statCard('Flashcards', s.total_flashcards, `${s.learned_flashcards} learned · ${s.difficult_flashcards} difficult`, 'flashcards', 'bg-amber-100 text-amber-600 dark:bg-amber-900/40 dark:text-amber-300'),
        statCard('Study streak', `${s.study_streak_days} d`, 'consecutive days', 'analytics', 'bg-rose-100 text-rose-600 dark:bg-rose-900/40 dark:text-rose-300'),
        statCard('Chunks indexed', s.total_chunks, 'vectors in ChromaDB', 'graph', 'bg-teal-100 text-teal-600 dark:bg-teal-900/40 dark:text-teal-300'),
        statCard('Diagrams', s.total_visualizations, `${s.total_knowledge_graphs} knowledge graphs`, 'viz', 'bg-indigo-100 text-indigo-600 dark:bg-indigo-900/40 dark:text-indigo-300'),
        statCard('Syllabus checks', s.total_syllabus_analyses, 'coverage analyses', 'syllabus', 'bg-emerald-100 text-emerald-600 dark:bg-emerald-900/40 dark:text-emerald-300'),
      ].join('');

      // ---- quiz score line chart ----
      const scoreEl = document.getElementById('score-chart');
      try { Charts.renderLine(scoreEl, data.score_history, { height: 240 }); } catch (e) { scoreEl.innerHTML = UI.error(e.message); }

      // ---- learning progress ----
      const p = s.learning_progress;
      document.getElementById('progress-panel').innerHTML = `
        <div class="flex flex-col items-center gap-3 py-2">
          <div class="relative flex h-28 w-28 items-center justify-center">
            <svg class="h-28 w-28 -rotate-90" viewBox="0 0 36 36">
              <circle cx="18" cy="18" r="15.9" fill="none" stroke="currentColor" class="text-slate-200 dark:text-slate-800" stroke-width="3.4"></circle>
              <circle cx="18" cy="18" r="15.9" fill="none" stroke="#4f46e5" stroke-width="3.4" stroke-linecap="round"
                stroke-dasharray="${p} ${100 - p}" pathLength="100"></circle>
            </svg>
            <span class="absolute text-xl font-bold">${p}%</span>
          </div>
          <div class="w-full space-y-1.5 text-xs">
            <div class="flex justify-between"><span class="text-slate-400">Avg quiz score</span><span class="font-medium">${s.average_quiz_score}%</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Cards mastered</span><span class="font-medium">${s.total_flashcards ? Math.round((s.learned_flashcards / s.total_flashcards) * 100) : 0}%</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Docs processed</span><span class="font-medium">${s.total_documents ? Math.round((s.ready_documents / s.total_documents) * 100) : 0}%</span></div>
          </div>
        </div>`;

      // ---- topic bar chart ----
      const topicEl = document.getElementById('topic-chart');
      const topics = [...data.weak_topics, ...data.strong_topics];
      try {
        Charts.renderBars(topicEl, topics.map((t) => ({ label: t.topic, value: t.accuracy })), {
          height: 250, emptyMessage: 'Take a quiz to see topic performance.',
        });
      } catch (e) { topicEl.innerHTML = UI.error(e.message); }

      // ---- recent activity ----
      const recentEl = document.getElementById('recent');
      if (!data.recent_activities.length) {
        recentEl.innerHTML = `<p class="py-8 text-center text-sm text-slate-400">No activity yet. Upload a PDF to get started.</p>`;
      } else {
        recentEl.innerHTML = `<ul class="space-y-2.5">${data.recent_activities.map((a) => `
          <li class="flex items-start gap-3">
            <span class="mt-0.5 tag bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">${UI.esc(ACTIVITY_LABELS[a.activity_type] || a.activity_type)}</span>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm">${UI.esc(a.description)}</p>
              <p class="text-xs text-slate-400">${UI.formatDate(a.created_at)}</p>
            </div>
          </li>`).join('')}</ul>`;
      }
    },
  };
})();
