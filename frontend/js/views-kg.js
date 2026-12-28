/* Knowledge Graph - topics, subtopics, concepts and relationships (click nodes for explanation) */
(function () {
  'use strict';

  window.ViewsKg = {
    async render(el, app) {
      el.innerHTML = `
        <div class="fade-enter grid gap-4 lg:grid-cols-[340px_1fr]">
          <div class="card h-fit p-5">
            <h3 class="mb-3 text-sm font-semibold">Build a knowledge graph</h3>
            <div class="space-y-3">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Source documents (optional if topic given)</label>
                <div id="kg-docs">${app.documentCheckboxes(app.readyDocuments(), 'kg-doc', app.readyDocuments().map((d) => d.id))}</div>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Topic / prompt</label>
                <input id="kg-topic" type="text" placeholder="e.g. Cell biology, Machine learning" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>
              <button id="kg-gen" class="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60">Generate graph</button>
              <p id="kg-msg" class="text-xs text-slate-400"></p>
            </div>

            <div class="mt-5 border-t border-slate-100 pt-4 dark:border-slate-800">
              <h4 class="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Saved graphs</h4>
              <div id="kg-list">${UI.loading()}</div>
            </div>
          </div>

          <div class="card flex min-h-[600px] flex-col p-5">
            <div id="kg-header" class="mb-2"></div>
            <div id="kg-canvas" class="relative flex-1">
              ${UI.empty({ icon: 'graph', title: 'No graph selected', message: 'Generate a knowledge graph to explore how concepts in your material relate to one another.' })}
            </div>
          </div>
        </div>`;

      document.getElementById('kg-gen').onclick = () => this.generate(app);
      await this.loadList(app);
    },

    async generate(app) {
      const btn = document.getElementById('kg-gen');
      const msg = document.getElementById('kg-msg');
      const docIds = app.checkedValues(document.getElementById('kg-docs'), 'kg-doc');
      const topic = document.getElementById('kg-topic').value.trim() || null;
      if (!docIds.length && !topic) { UI.toast('Select a document or enter a topic.', 'warning'); return; }
      btn.disabled = true;
      btn.textContent = 'Building…';
      msg.textContent = docIds.length
        ? 'The AI is mapping topics, subtopics and their relationships.'
        : 'The AI is building a knowledge graph for your topic.';
      try {
        const graph = await Api.generateGraph({
          document_ids: docIds,
          topic,
        });
        msg.textContent = '';
        UI.toast('Knowledge graph ready.', 'success');
        await this.loadList(app);
        this.show(graph);
      } catch (err) {
        msg.textContent = '';
        app.handleError(err);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Generate graph';
      }
    },

    async loadList(app) {
      const el = document.getElementById('kg-list');
      if (!el) return;
      try {
        const items = await Api.listGraphs();
        if (!items.length) { el.innerHTML = `<p class="py-4 text-center text-xs text-slate-400">No graphs yet.</p>`; return; }
        el.innerHTML = `<div class="space-y-1.5">${items.map((g) => `
          <div class="group flex items-center gap-1 rounded-lg">
            <button data-open="${g.id}" class="flex-1 truncate rounded-lg px-2.5 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800">
              <span class="block truncate font-medium">${UI.esc(g.title)}</span>
              <span class="text-xs text-slate-400">${g.nodes.length} concepts${!g.document_id ? ' · AI' : ''} · ${UI.formatDate(g.created_at)}</span>
            </button>
            <button data-del="${g.id}" class="rounded-lg p-1.5 text-slate-400 opacity-0 hover:bg-red-50 hover:text-red-500 group-hover:opacity-100 dark:hover:bg-red-950/40">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>
            </button>
          </div>`).join('')}</div>`;
        el.querySelectorAll('[data-open]').forEach((b) => (b.onclick = () => {
          const g = items.find((x) => x.id === Number(b.dataset.open));
          if (g) this.show(g);
        }));
        el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => this.remove(Number(b.dataset.del), app)));
      } catch (err) {
        el.innerHTML = `<p class="text-xs text-red-500">${UI.esc(err.message)}</p>`;
      }
    },

    show(graph) {
      const header = document.getElementById('kg-header');
      const canvas = document.getElementById('kg-canvas');
      header.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <h3 class="truncate text-sm font-semibold">${UI.esc(graph.title)}</h3>
              ${!graph.document_id ? `<span class="tag bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300">General AI</span>` : ''}
            </div>
            <p class="text-xs text-slate-400">${graph.nodes.length} concepts · ${graph.edges.length} relationships</p>
          </div>
          <div class="flex gap-2">
            <button id="kg-png" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">PNG</button>
            <button id="kg-svg" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">SVG</button>
          </div>
        </div>
        ${graph.summary ? `<p class="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">${UI.esc(graph.summary)}</p>` : ''}
        <p class="mt-2 text-xs text-slate-400">Click a node to read its explanation from your PDF.</p>`;

      const spec = { nodes: graph.nodes, edges: graph.edges };
      canvas.innerHTML = '';
      try {
        Charts.renderGraph(canvas, spec, { height: 600, charge: -420, linkDistance: 130, onNodeClick: (n) => this.showNode(n) });
      } catch (e) { canvas.innerHTML = UI.error(e.message); return; }

      document.getElementById('kg-png').onclick = () => Charts.exportElement(canvas, 'knowledge-graph', 'png');
      document.getElementById('kg-svg').onclick = () => Charts.exportElement(canvas, 'knowledge-graph', 'svg');
    },

    showNode(node) {
      UI.modal({
        title: node.label || 'Concept',
        size: 'md',
        body: `
          <div class="space-y-2 text-sm">
            ${node.level || node.group ? `<div class="flex gap-2">${node.level ? `<span class="tag bg-brand-100 text-brand-700 dark:bg-brand-900/40 dark:text-brand-300">${UI.esc(node.level)}</span>` : ''}${node.group ? `<span class="tag bg-slate-100 text-slate-500 dark:bg-slate-800">${UI.esc(node.group)}</span>` : ''}</div>` : ''}
            <p class="prose-study">${UI.esc(node.explanation || 'No explanation was provided for this concept.')}</p>
            ${node.page ? `<p class="text-xs text-slate-400">Source: page ${node.page}</p>` : ''}
          </div>`,
        actions: [{ label: 'Close', primary: true }],
      });
    },

    async remove(graphId, app) {
      const ok = await UI.confirm('Delete this knowledge graph?', { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteGraph(graphId);
        UI.toast('Knowledge graph deleted.', 'success');
        document.getElementById('kg-canvas').innerHTML = UI.empty({ icon: 'graph', title: 'No graph selected' });
        document.getElementById('kg-header').innerHTML = '';
        this.loadList(app);
      } catch (err) { app.handleError(err); }
    },
  };
})();
