/* AI Flashcards - generate, flip, shuffle, mark learned/difficult, revision mode */
(function () {
  'use strict';

  window.ViewsFlashcards = {
    _cards: [],
    _order: [],
    _pos: 0,
    _flipped: false,

    async render(el, app) {
      el.innerHTML = `
        <div class="fade-enter grid gap-4 lg:grid-cols-[360px_1fr]">
          <div class="card h-fit p-5">
            <h3 class="mb-3 text-sm font-semibold">Generate flashcards</h3>
            <div class="space-y-3">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Source documents (optional if topic given)</label>
                <div id="fc-docs">${app.documentCheckboxes(app.readyDocuments(), 'fc-doc', app.readyDocuments().map((d) => d.id))}</div>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Cards</label>
                  <input id="fc-num" type="number" min="1" max="50" value="10" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
                <div>
                  <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Focus topic</label>
                  <input id="fc-topic" type="text" placeholder="optional" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
                </div>
              </div>
              <button id="fc-gen" class="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60">Generate flashcards</button>
              <p id="fc-msg" class="text-xs text-slate-400"></p>
            </div>
            <div class="mt-5 border-t border-slate-100 pt-4 dark:border-slate-800">
              <h4 class="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Progress</h4>
              <div id="fc-stats">${UI.loading()}</div>
            </div>
          </div>

          <div class="space-y-4">
            <div class="flex flex-wrap items-center gap-2">
              <button id="fc-mode-all" class="fc-mode rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white">All cards</button>
              <button id="fc-mode-rev" class="fc-mode rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">Revision mode</button>
              <div class="ml-auto flex gap-2">
                <button id="fc-shuffle" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">Shuffle</button>
                <button id="fc-refresh" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">Refresh</button>
              </div>
            </div>

            <div id="fc-viewer"></div>

            <div>
              <h3 class="mb-2 text-sm font-semibold">All cards</h3>
              <div id="fc-grid">${UI.loading()}</div>
            </div>
          </div>
        </div>`;

      document.getElementById('fc-gen').onclick = () => this.generate(app);
      document.getElementById('fc-refresh').onclick = () => this.load(app);
      document.getElementById('fc-shuffle').onclick = () => this.shuffle();
      document.getElementById('fc-mode-all').onclick = () => this.setMode('all', app);
      document.getElementById('fc-mode-rev').onclick = () => this.setMode('revision', app);
      this._mode = 'all';
      await this.load(app);
    },

    async generate(app) {
      const btn = document.getElementById('fc-gen');
      const msg = document.getElementById('fc-msg');
      const docIds = app.checkedValues(document.getElementById('fc-docs'), 'fc-doc');
      const topic = document.getElementById('fc-topic').value.trim() || null;
      if (!docIds.length && !topic) { UI.toast('Select a document or enter a focus topic.', 'warning'); return; }
      btn.disabled = true;
      btn.textContent = 'Generating…';
      msg.textContent = docIds.length
        ? 'The AI is creating flashcards from your documents.'
        : 'The AI is creating flashcards for your topic.';
      try {
        const cards = await Api.generateFlashcards({
          document_ids: docIds,
          num_cards: Number(document.getElementById('fc-num').value) || 10,
          topic,
        });
        UI.toast(`${cards.length} flashcards created.`, 'success');
        msg.textContent = '';
        await this.load(app);
      } catch (err) {
        msg.textContent = '';
        app.handleError(err);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Generate flashcards';
      }
    },

    async setMode(mode, app) {
      this._mode = mode;
      document.getElementById('fc-mode-all').className = 'fc-mode rounded-lg px-3 py-1.5 text-xs ' + (mode === 'all' ? 'bg-brand-600 font-semibold text-white' : 'border border-slate-300 font-medium dark:border-slate-700');
      document.getElementById('fc-mode-rev').className = 'fc-mode rounded-lg px-3 py-1.5 text-xs ' + (mode === 'revision' ? 'bg-brand-600 font-semibold text-white' : 'border border-slate-300 font-medium dark:border-slate-700');
      await this.load(app);
    },

    async load(app) {
      try {
        const query = { revision_mode: this._mode === 'revision' };
        const [cards, stats] = await Promise.all([Api.listFlashcards(query), Api.flashcardStats()]);
        this._cards = cards;
        this._order = cards.map((_, i) => i);
        this._pos = 0;
        this._flipped = false;
        this.renderStats(stats);
        this.renderViewer();
        this.renderGrid(app);
      } catch (err) {
        document.getElementById('fc-viewer').innerHTML = UI.error(err.message);
      }
    },

    renderStats(s) {
      const el = document.getElementById('fc-stats');
      const rows = [['Total', s.total], ['New', s.new], ['Learning', s.learning], ['Learned', s.learned], ['Difficult', s.difficult]];
      const pct = s.total ? Math.round((s.learned / s.total) * 100) : 0;
      el.innerHTML = `
        ${UI.progressBar(pct)}
        <p class="mt-1.5 text-xs text-slate-400">${pct}% mastered</p>
        <div class="mt-3 space-y-1.5 text-xs">${rows.map(([l, v]) => `<div class="flex justify-between"><span class="text-slate-400">${l}</span><span class="font-medium">${v}</span></div>`).join('')}</div>`;
    },

    renderViewer() {
      const el = document.getElementById('fc-viewer');
      const cards = this._cards;
      if (!cards.length) {
        el.innerHTML = UI.empty({ icon: 'flashcards', title: this._mode === 'revision' ? 'Nothing to revise' : 'No flashcards yet', message: this._mode === 'revision' ? 'Cards marked as learning or difficult appear here.' : 'Generate flashcards from your PDFs to start revising.' });
        return;
      }
      if (this._pos >= cards.length) this._pos = 0;
      const c = cards[this._pos];
      el.innerHTML = `
        <div class="card p-6">
          <div class="mb-3 flex items-center justify-between text-xs text-slate-400">
            <span>Card ${this._pos + 1} of ${cards.length}</span>
            <div class="flex items-center gap-2">
              ${c.source_page ? `<span class="tag bg-slate-100 dark:bg-slate-800">p.${c.source_page}</span>` : ''}
              <span class="tag ${this._statusClass(c.status)}">${UI.esc(c.status)}</span>
            </div>
          </div>

          <div id="fc-card" class="flip-card mx-auto h-64 w-full max-w-2xl cursor-pointer">
            <div class="flip-card-inner relative h-full w-full">
              <div class="flip-face flex flex-col items-center justify-center rounded-2xl border-2 border-brand-200 bg-gradient-to-br from-brand-50 to-white p-6 text-center dark:border-brand-800 dark:from-brand-950/40 dark:to-slate-900">
                <p class="mb-2 text-xs uppercase tracking-wide text-brand-500">Question</p>
                <p class="text-lg font-semibold">${UI.esc(c.front)}</p>
                <p class="mt-4 text-xs text-slate-400">Click to reveal</p>
              </div>
              <div class="flip-face flip-back flex flex-col items-center justify-center overflow-y-auto rounded-2xl border-2 border-slate-200 bg-white p-6 text-center dark:border-slate-700 dark:bg-slate-900">
                <p class="mb-2 text-xs uppercase tracking-wide text-slate-400">Answer</p>
                <p class="text-sm leading-relaxed">${UI.esc(c.back)}</p>
                ${c.keywords && c.keywords.length ? `<div class="mt-3 flex flex-wrap justify-center gap-1">${c.keywords.map((k) => `<span class="tag bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">${UI.esc(k)}</span>`).join('')}</div>` : ''}
              </div>
            </div>
          </div>

          <div class="mt-4 flex items-center justify-between gap-2">
            <button id="fc-prev" class="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium disabled:opacity-40 dark:border-slate-700">Previous</button>
            <div class="flex gap-2">
              <button id="fc-difficult" class="rounded-lg border border-amber-300 px-3 py-2 text-sm font-medium text-amber-600 hover:bg-amber-50 dark:border-amber-700 dark:hover:bg-amber-950/30">Mark difficult</button>
              <button id="fc-learned" class="rounded-lg border border-emerald-300 px-3 py-2 text-sm font-medium text-emerald-600 hover:bg-emerald-50 dark:border-emerald-700 dark:hover:bg-emerald-950/30">Mark learned</button>
            </div>
            <button id="fc-next" class="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700">Next</button>
          </div>
        </div>`;

      document.getElementById('fc-card').onclick = () => {
        this._flipped = !this._flipped;
        document.getElementById('fc-card').classList.toggle('flipped', this._flipped);
      };
      document.getElementById('fc-prev').onclick = () => this.move(-1);
      document.getElementById('fc-next').onclick = () => this.move(1);
      document.getElementById('fc-learned').onclick = () => this.review(c.id, 'learned');
      document.getElementById('fc-difficult').onclick = () => this.review(c.id, 'difficult');
      if (this._flipped) document.getElementById('fc-card').classList.add('flipped');
    },

    _statusClass(status) {
      return {
        learned: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
        difficult: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
        learning: 'bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300',
        new: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
      }[status] || 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300';
    },

    move(delta) {
      const n = this._cards.length;
      if (!n) return;
      this._pos = (this._pos + delta + n) % n;
      this._flipped = false;
      this.renderViewer();
    },

    shuffle() {
      const order = this._order.slice();
      for (let i = order.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [order[i], order[j]] = [order[j], order[i]];
      }
      this._cards = order.map((i) => this._cards[i]);
      this._pos = 0;
      this._flipped = false;
      this.renderViewer();
      UI.toast('Cards shuffled.', 'info');
    },

    async review(cardId, status) {
      try {
        await Api.reviewFlashcard(cardId, status);
        UI.toast(status === 'learned' ? 'Marked as learned.' : 'Marked as difficult.', 'success');
        const card = this._cards.find((c) => c.id === cardId);
        if (card) card.status = status;
        const stats = await Api.flashcardStats();
        this.renderStats(stats);
        this.renderViewer();
      } catch (err) { App.handleError(err); }
    },

    renderGrid(app) {
      const el = document.getElementById('fc-grid');
      if (!this._cards.length) { el.innerHTML = `<p class="py-6 text-center text-sm text-slate-400">No cards in this view.</p>`; return; }
      el.innerHTML = `<div class="grid gap-3 md:grid-cols-2">${this._cards.map((c) => `
        <div class="card p-3.5">
          <div class="flex items-start justify-between gap-2">
            <p class="line-clamp-2 text-sm font-medium">${UI.esc(c.front)}</p>
            <button data-del="${c.id}" class="flex-none rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-500 dark:hover:bg-red-950/40">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>
            </button>
          </div>
          <p class="mt-1 line-clamp-2 text-xs text-slate-400">${UI.esc(c.back)}</p>
          <div class="mt-2 flex items-center gap-2">
            <span class="tag ${this._statusClass(c.status)}">${UI.esc(c.status)}</span>
            ${c.source_page ? `<span class="tag bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">p.${c.source_page}</span>` : ''}
          </div>
        </div>`).join('')}</div>`;
      el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => this.remove(Number(b.dataset.del), app)));
    },

    async remove(cardId, app) {
      const ok = await UI.confirm('Delete this flashcard?', { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteFlashcard(cardId);
        UI.toast('Flashcard deleted.', 'success');
        await this.load(app);
      } catch (err) { app.handleError(err); }
    },
  };
})();
