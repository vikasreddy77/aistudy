/* AI Quiz Generator - generate, take (timer, navigate), submit, auto-evaluate, review */
(function () {
  'use strict';

  const QTYPES = [
    ['mcq', 'Multiple choice'],
    ['truefalse', 'True / False'],
    ['fillblank', 'Fill in the blank'],
    ['short', 'Short answer'],
    ['conceptual', 'Conceptual'],
    ['application', 'Application-based'],
  ];

  const ViewsQuiz = {
    _run: null,
    _timer: null,

    async render(el, app) {
      this._stopTimer();
      el.innerHTML = `
        <div class="fade-enter grid gap-4 lg:grid-cols-[400px_1fr]">
          <div class="card h-fit p-5">
            <h3 class="mb-3 text-sm font-semibold">Generate a quiz</h3>
            <div class="space-y-3">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Source documents (optional if topic given)</label>
                <div id="quiz-docs">${app.documentCheckboxes(app.readyDocuments(), 'quiz-doc', app.readyDocuments().map((d) => d.id))}</div>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Questions</label>
                  <input id="quiz-num" type="number" min="1" max="50" value="10" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
                <div>
                  <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Difficulty</label>
                  <select id="quiz-diff" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                    <option value="easy">Easy</option>
                    <option value="medium" selected>Medium</option>
                    <option value="hard">Hard</option>
                  </select>
                </div>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Question types</label>
                <div id="quiz-types" class="grid grid-cols-2 gap-1.5">
                  ${QTYPES.map(([v, l]) => `
                    <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs dark:border-slate-700">
                      <input type="checkbox" value="${v}" ${v === 'mcq' ? 'checked' : ''} class="h-3.5 w-3.5 rounded border-slate-300 text-brand-600 dark:border-slate-600" />
                      <span>${l}</span>
                    </label>`).join('')}
                </div>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Focus topic</label>
                  <input id="quiz-topic" type="text" placeholder="optional" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
                <div>
                  <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Timer (min)</label>
                  <input id="quiz-timer" type="number" min="0" max="300" value="0" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
              </div>
              <button id="quiz-gen" class="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60">Generate quiz</button>
              <p id="quiz-msg" class="text-xs text-slate-400"></p>
            </div>
          </div>

          <div>
            <div class="mb-3 flex items-center justify-between">
              <h3 class="text-sm font-semibold">Saved quizzes</h3>
              <button id="quiz-refresh" class="rounded-lg px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Refresh</button>
            </div>
            <div id="quiz-list">${UI.loading('Loading quizzes…')}</div>
          </div>
        </div>`;

      document.getElementById('quiz-gen').onclick = () => this.generate(app);
      document.getElementById('quiz-refresh').onclick = () => this.loadList(app);
      await this.loadList(app);
    },

    async generate(app) {
      const btn = document.getElementById('quiz-gen');
      const msg = document.getElementById('quiz-msg');
      const docIds = app.checkedValues(document.getElementById('quiz-docs'), 'quiz-doc');
      const topic = document.getElementById('quiz-topic').value.trim() || null;
      if (!docIds.length && !topic) { UI.toast('Select a document or enter a focus topic.', 'warning'); return; }
      const questionTypes = Array.from(document.querySelectorAll('#quiz-types input:checked')).map((c) => c.value);
      if (!questionTypes.length) { UI.toast('Select at least one question type.', 'warning'); return; }

      btn.disabled = true;
      btn.textContent = 'Generating…';
      msg.textContent = docIds.length
        ? 'The AI is reading your documents and authoring questions.'
        : 'The AI is authoring quiz questions for your topic.';
      try {
        const quiz = await Api.generateQuiz({
          document_ids: docIds,
          num_questions: Number(document.getElementById('quiz-num').value) || 10,
          question_types: questionTypes,
          difficulty: document.getElementById('quiz-diff').value,
          topic,
          timer_minutes: Number(document.getElementById('quiz-timer').value) || 0,
        });
        msg.textContent = '';
        UI.toast(`Quiz ready with ${quiz.question_count} questions.`, 'success');
        await this.loadList(app);
        this.start(quiz.id, app);
      } catch (err) {
        msg.textContent = '';
        app.handleError(err);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Generate quiz';
      }
    },

    async loadList(app) {
      const el = document.getElementById('quiz-list');
      if (!el) return;
      try {
        const quizzes = await Api.listQuizzes();
        if (!quizzes.length) {
          el.innerHTML = UI.empty({ icon: 'quiz', title: 'No quizzes yet', message: 'Generate MCQs, true/false and short-answer questions from your PDFs.' });
          return;
        }
        el.innerHTML = `<div class="space-y-3">${quizzes.map((q) => `
          <div class="card p-4">
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0">
                <p class="truncate text-sm font-semibold">${UI.esc(q.title)}</p>
                <p class="mt-0.5 text-xs text-slate-400">${q.question_count} questions · ${q.difficulty}${!q.document_id ? ' · AI' : ''}${q.topic ? ' · ' + UI.esc(q.topic) : ''} · ${UI.formatDate(q.created_at)}</p>
              </div>
              <div class="flex flex-none gap-1">
                <button data-start="${q.id}" class="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700">Start</button>
                <button data-del="${q.id}" class="rounded-lg px-2 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40">Delete</button>
              </div>
            </div>
          </div>`).join('')}</div>`;

        el.querySelectorAll('[data-start]').forEach((b) => (b.onclick = () => this.start(Number(b.dataset.start), app)));
        el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => this.remove(Number(b.dataset.del), app)));
      } catch (err) {
        el.innerHTML = UI.error(err.message);
      }
    },

    async remove(quizId, app) {
      const ok = await UI.confirm('Delete this quiz and its attempts?', { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteQuiz(quizId);
        UI.toast('Quiz deleted.', 'success');
        this.loadList(app);
      } catch (err) { app.handleError(err); }
    },

    /* ------------------------------------------------------------------ */
    /* Taking a quiz                                                      */
    /* ------------------------------------------------------------------ */
    async start(quizId, app) {
      const el = document.getElementById('view');
      el.innerHTML = UI.loading('Preparing quiz…');
      let quiz;
      try {
        quiz = await Api.getQuiz(quizId);
      } catch (err) { el.innerHTML = UI.error(err.message); return; }

      const answers = {};
      let index = 0;
      let remaining = (quiz.timer_minutes || 0) * 60;
      const startedAt = Date.now();

      const state = { quiz, answers, index: 0 };
      this._run = state;

      const total = quiz.questions.length;

      const render = () => {
        const q = quiz.questions[index];
        const answered = Object.keys(answers).length;
        el.innerHTML = `
          <div class="fade-enter mx-auto max-w-3xl space-y-4">
            <div class="flex items-center justify-between gap-3">
              <div class="min-w-0">
                <h2 class="truncate text-base font-semibold">${UI.esc(quiz.title)}</h2>
                <p class="text-xs text-slate-400">${total} questions · ${quiz.difficulty}</p>
              </div>
              <div class="flex items-center gap-2">
                <span id="quiz-clock" class="rounded-lg bg-slate-100 px-3 py-1.5 text-sm font-semibold tabular-nums dark:bg-slate-800 ${quiz.timer_minutes ? '' : 'hidden'}">--:--</span>
                <button id="quiz-exit" class="rounded-lg px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800">Exit</button>
              </div>
            </div>

            <div class="flex items-center gap-2 text-xs text-slate-400">
              <span>Question ${index + 1} of ${total}</span>
              <span class="ml-auto">${answered} answered</span>
            </div>
            <div>${UI.progressBar(Math.round(((index + 1) / total) * 100))}</div>

            <div class="card p-5">
              <div class="mb-3 flex items-center gap-2">
                <span class="tag bg-brand-100 text-brand-700 dark:bg-brand-900/40 dark:text-brand-300">${UI.esc(q.qtype)}</span>
                ${q.topic ? `<span class="tag bg-slate-100 text-slate-500 dark:bg-slate-800">${UI.esc(q.topic)}</span>` : ''}
                ${q.source_page ? `<span class="tag bg-slate-100 text-slate-500 dark:bg-slate-800">p.${q.source_page}</span>` : ''}
              </div>
              <p class="text-sm font-medium leading-relaxed">${UI.esc(q.question)}</p>
              <div id="quiz-answer" class="mt-4 space-y-2"></div>
            </div>

            <div class="flex items-center justify-between gap-2">
              <button id="quiz-prev" class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium disabled:opacity-40 dark:border-slate-700" ${index === 0 ? 'disabled' : ''}>Previous</button>
              <div class="flex gap-2">
                ${index < total - 1
                  ? `<button id="quiz-next" class="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700">Next</button>`
                  : `<button id="quiz-submit" class="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700">Submit quiz</button>`}
              </div>
            </div>
          </div>`;

        this.renderAnswer(q, answers, render);
        document.getElementById('quiz-prev').onclick = () => { if (index > 0) { index--; state.index = index; render(); } };
        const next = document.getElementById('quiz-next');
        if (next) next.onclick = () => { index++; state.index = index; render(); };
        const submit = document.getElementById('quiz-submit');
        if (submit) submit.onclick = () => this.submit(app, quiz.id, answers, Math.round((Date.now() - startedAt) / 1000));
        document.getElementById('quiz-exit').onclick = async () => {
          if (await UI.confirm('Exit this quiz? Your progress will be lost.', { danger: true, confirmLabel: 'Exit' })) {
            this._stopTimer();
            app.route();
          }
        };
      };

      render();

      if (quiz.timer_minutes > 0) {
        this._stopTimer();
        const paint = () => {
          const clockEl = document.getElementById('quiz-clock');
          if (!clockEl) return;
          const m = String(Math.floor(Math.max(0, remaining) / 60)).padStart(2, '0');
          const s = String(Math.max(0, remaining % 60)).padStart(2, '0');
          clockEl.textContent = `${m}:${s}`;
          clockEl.classList.toggle('bg-red-100', remaining <= 30);
          clockEl.classList.toggle('text-red-600', remaining <= 30);
        };
        paint();
        this._timer = setInterval(() => {
          remaining--;
          paint();
          if (remaining <= 0) {
            this._stopTimer();
            UI.toast('Time is up - submitting your quiz.', 'warning');
            this.submit(app, quiz.id, answers, Math.round((Date.now() - startedAt) / 1000));
          }
        }, 1000);
      }
    },

    renderAnswer(q, answers, rerender) {
      const box = document.getElementById('quiz-answer');
      const current = answers[q.id] || '';
      const name = `ans-${q.id}`;

      if (q.qtype === 'mcq' || q.qtype === 'truefalse') {
        const options = (q.options && q.options.length) ? q.options : ['True', 'False'];
        box.innerHTML = options.map((opt, i) => `
          <label class="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm transition hover:border-brand-400 has-[:checked]:border-brand-500 has-[:checked]:bg-brand-50 dark:border-slate-700 dark:hover:border-brand-500 dark:has-[:checked]:bg-brand-900/20">
            <input type="radio" name="${name}" value="${UI.esc(opt)}" ${current === opt ? 'checked' : ''} class="mt-0.5 h-4 w-4 text-brand-600 focus:ring-brand-500" />
            <span><span class="mr-1 font-semibold text-slate-400">${String.fromCharCode(65 + i)}.</span>${UI.esc(opt)}</span>
          </label>`).join('');
        box.querySelectorAll('input').forEach((inp) => (inp.onchange = () => { answers[q.id] = inp.value; this._run.index = q.order_index; }));
      } else if (q.qtype === 'fillblank') {
        box.innerHTML = `<input type="text" value="${UI.esc(current)}" placeholder="Type the missing word or phrase…" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800" />`;
        const inp = box.querySelector('input');
        inp.oninput = () => { answers[q.id] = inp.value; };
      } else {
        box.innerHTML = `<textarea rows="4" placeholder="Write your answer…" class="w-full resize-none rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800">${UI.esc(current)}</textarea>`;
        const ta = box.querySelector('textarea');
        ta.oninput = () => { answers[q.id] = ta.value; };
      }
    },

    async submit(app, quizId, answers, elapsed) {
      this._stopTimer();
      const el = document.getElementById('view');
      const payload = {
        answers: Object.entries(answers).map(([qid, ans]) => ({ question_id: Number(qid), answer: ans })),
        time_taken_seconds: elapsed,
      };
      el.innerHTML = UI.loading('Evaluating your answers…');
      try {
        const result = await Api.submitQuiz(quizId, payload);
        this.showResult(el, result, app);
      } catch (err) {
        el.innerHTML = `<div class="mx-auto max-w-2xl space-y-3">${UI.error(err.message)}<button onclick="App.route()" class="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white">Back to quizzes</button></div>`;
      }
    },

    showResult(el, result, app) {
      const a = result.attempt;
      const byTopic = (a.analysis && a.analysis.by_topic) || [];
      const byType = (a.analysis && a.analysis.by_type) || [];
      const scoreColor = a.percentage >= 80 ? 'text-emerald-500' : a.percentage >= 60 ? 'text-amber-500' : 'text-red-500';

      el.innerHTML = `
        <div class="fade-enter mx-auto max-w-4xl space-y-4">
          <div class="card p-6 text-center">
            <p class="text-xs uppercase tracking-wide text-slate-400">Your score</p>
            <p class="mt-1 text-5xl font-bold ${scoreColor}">${a.percentage}%</p>
            <p class="mt-1 text-sm text-slate-400">${a.correct_count} of ${a.total_questions} correct · ${a.time_taken_seconds}s</p>
            <div class="mt-4 flex justify-center gap-2">
              <button id="res-back" class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700">Back to quizzes</button>
              <button id="res-retry" class="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700">Generate another</button>
            </div>
          </div>

          ${a.weak_topics && a.weak_topics.length ? `
          <div class="card p-5">
            <h3 class="mb-2 text-sm font-semibold text-amber-600 dark:text-amber-400">Weak topics to revise</h3>
            <div class="flex flex-wrap gap-2">${a.weak_topics.map((t) => `<span class="tag bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300">${UI.esc(t)}</span>`).join('')}</div>
          </div>` : `
          <div class="card p-5"><h3 class="text-sm font-semibold text-emerald-600 dark:text-emerald-400">Strong performance across all topics.</h3></div>`}

          <div class="grid gap-4 sm:grid-cols-2">
            <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">By topic</h3><div id="res-topic">${UI.loading()}</div></div>
            <div class="card p-5"><h3 class="mb-3 text-sm font-semibold">By question type</h3><div id="res-type">${UI.loading()}</div></div>
          </div>

          <div>
            <h3 class="mb-3 text-sm font-semibold">Answer review</h3>
            <div class="space-y-3">${result.results.map((r, i) => this.reviewCard(r, i)).join('')}</div>
          </div>
        </div>`;

      try { Charts.renderBars(document.getElementById('res-topic'), byTopic.map((t) => ({ label: t.topic, value: t.accuracy })), { height: 220 }); } catch (_) {}
      try { Charts.renderBars(document.getElementById('res-type'), byType.map((t) => ({ label: t.type, value: t.accuracy })), { height: 220 }); } catch (_) {}

      document.getElementById('res-back').onclick = () => app.route();
      document.getElementById('res-retry').onclick = () => app.navigate('quiz', true);
    },

    reviewCard(r, i) {
      const opts = (r.options && r.options.length) ? `<div class="mt-2 space-y-1">${r.options.map((o) => {
        const isCorrect = o === r.correct_answer;
        const isChosen = o === r.user_answer;
        let cls = 'border-slate-200 dark:border-slate-700';
        if (isCorrect) cls = 'border-emerald-300 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-950/30';
        else if (isChosen) cls = 'border-red-300 bg-red-50 dark:border-red-800 dark:bg-red-950/30';
        return `<div class="rounded-lg border ${cls} px-3 py-1.5 text-xs">${UI.esc(o)} ${isCorrect ? '<span class="font-semibold text-emerald-600 dark:text-emerald-400">✓ correct</span>' : (isChosen ? '<span class="font-semibold text-red-500">your answer</span>' : '')}</div>`;
      }).join('')}</div>` : '';

      return `<div class="card p-4">
        <div class="flex items-start gap-3">
          <span class="mt-0.5 flex h-6 w-6 flex-none items-center justify-center rounded-full text-xs font-bold ${r.is_correct ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-300' : 'bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300'}">${r.is_correct ? '✓' : '✕'}</span>
          <div class="min-w-0 flex-1">
            <p class="text-sm font-medium">${i + 1}. ${UI.esc(r.question)}</p>
            ${opts}
            ${r.qtype !== 'mcq' && r.qtype !== 'truefalse' ? `
              <div class="mt-2 space-y-1 text-xs">
                <p class="text-slate-400">Your answer: <span class="${r.is_correct ? 'text-emerald-600' : 'text-red-500'}">${UI.esc(r.user_answer) || '—'}</span></p>
                <p class="text-slate-400">Correct answer: <span class="text-emerald-600 dark:text-emerald-400">${UI.esc(r.correct_answer)}</span></p>
              </div>` : ''}
            ${r.explanation ? `<p class="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500 dark:bg-slate-800/60 dark:text-slate-400"><span class="font-semibold">Explanation:</span> ${UI.esc(r.explanation)}</p>` : ''}
            ${r.source_page ? `<p class="mt-1.5 text-xs text-slate-400">Source: page ${r.source_page}</p>` : ''}
          </div>
        </div>
      </div>`;
    },

    _stopTimer() {
      if (this._timer) { clearInterval(this._timer); this._timer = null; }
    },
  };

  window.ViewsQuiz = ViewsQuiz;
})();
