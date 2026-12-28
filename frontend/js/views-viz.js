/* AI Visualizations - flowcharts, mind maps, concept maps, process, comparison, hierarchy */
(function () {
  'use strict';

  const VIZ_META = [
    ['flowchart', 'Flowchart', 'flowchart'],
    ['mindmap', 'Mind map', 'graph'],
    ['concept_map', 'Concept map', 'graph'],
    ['process', 'Process diagram', 'flowchart'],
    ['comparison', 'Comparison chart', 'graph'],
    ['hierarchy', 'Hierarchical diagram', 'tree'],
  ];

  window.ViewsViz = {
    async render(el, app) {
      el.innerHTML = `
        <div class="fade-enter grid gap-4 lg:grid-cols-[340px_1fr]">
          <div class="card h-fit p-5">
            <h3 class="mb-3 text-sm font-semibold">Generate a diagram</h3>
            <div class="space-y-3">
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Source documents (optional if topic given)</label>
                <div id="viz-docs">${app.documentCheckboxes(app.readyDocuments(), 'viz-doc', app.readyDocuments().map((d) => d.id))}</div>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Diagram type</label>
                <select id="viz-type" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800">
                  ${VIZ_META.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}
                </select>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400">Topic / prompt</label>
                <input id="viz-topic" type="text" placeholder="e.g. Binary search, Login flow, Water cycle" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800" />
              </div>
              <button id="viz-gen" class="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60">Generate diagram</button>
              <p id="viz-msg" class="text-xs text-slate-400"></p>
            </div>

            <div class="mt-5 border-t border-slate-100 pt-4 dark:border-slate-800">
              <h4 class="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Saved diagrams</h4>
              <div id="viz-list">${UI.loading()}</div>
            </div>
          </div>

          <div class="card flex min-h-[560px] flex-col p-5">
            <div id="viz-header" class="mb-2"></div>
            <div id="viz-canvas" class="relative flex-1">
              ${UI.empty({ icon: 'viz', title: 'No diagram selected', message: 'Generate a diagram or pick one from the list to visualise your material.' })}
            </div>
          </div>
        </div>`;

      document.getElementById('viz-gen').onclick = () => this.generate(app);
      await this.loadList(app);
    },

    async generate(app) {
      const btn = document.getElementById('viz-gen');
      const msg = document.getElementById('viz-msg');
      const docIds = app.checkedValues(document.getElementById('viz-docs'), 'viz-doc');
      const topic = document.getElementById('viz-topic').value.trim() || null;
      if (!docIds.length && !topic) { UI.toast('Select a document or enter a topic.', 'warning'); return; }
      btn.disabled = true;
      btn.textContent = 'Generating…';
      msg.textContent = docIds.length
        ? 'The AI is analysing your documents and building the diagram structure.'
        : 'The AI is generating a custom diagram for your topic.';
      try {
        const viz = await Api.generateVisualization({
          document_ids: docIds,
          viz_type: document.getElementById('viz-type').value,
          topic,
        });
        msg.textContent = '';
        UI.toast('Diagram generated.', 'success');
        await this.loadList(app);
        this.show(viz);
      } catch (err) {
        msg.textContent = '';
        app.handleError(err);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Generate diagram';
      }
    },

    async loadList(app) {
      const el = document.getElementById('viz-list');
      if (!el) return;
      try {
        const items = await Api.listVisualizations();
        if (!items.length) { el.innerHTML = `<p class="py-4 text-center text-xs text-slate-400">No diagrams yet.</p>`; return; }
        el.innerHTML = `<div class="space-y-1.5">${items.map((v) => `
          <div class="group flex items-center gap-1 rounded-lg">
            <button data-open="${v.id}" class="flex-1 truncate rounded-lg px-2.5 py-2 text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800">
              <span class="block truncate font-medium">${UI.esc(v.title)}</span>
              <span class="text-xs text-slate-400">${UI.esc(v.viz_type.replace('_', ' '))}${!v.document_id ? ' · AI' : ''} · ${UI.formatDate(v.created_at)}</span>
            </button>
            <button data-del="${v.id}" class="rounded-lg p-1.5 text-slate-400 opacity-0 hover:bg-red-50 hover:text-red-500 group-hover:opacity-100 dark:hover:bg-red-950/40">
              <svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/></svg>
            </button>
          </div>`).join('')}</div>`;
        el.querySelectorAll('[data-open]').forEach((b) => (b.onclick = () => {
          const v = items.find((x) => x.id === Number(b.dataset.open));
          if (v) this.show(v);
        }));
        el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = () => this.remove(Number(b.dataset.del), app)));
      } catch (err) {
        el.innerHTML = `<p class="text-xs text-red-500">${UI.esc(err.message)}</p>`;
      }
    },

    show(viz) {
      const header = document.getElementById('viz-header');
      const canvas = document.getElementById('viz-canvas');
      const meta = VIZ_META.find(([v]) => v === viz.viz_type);
      const spec = viz.spec || { nodes: [], edges: [] };
      const mermaidCode = spec.mermaid || this._toMermaid(viz);
      header.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <h3 class="truncate text-sm font-semibold">${UI.esc(viz.title)}</h3>
              ${!viz.document_id ? `<span class="tag bg-indigo-100 text-indigo-700 dark:bg-indigo-900/40 dark:text-indigo-300">General AI</span>` : ''}
            </div>
            <p class="text-xs text-slate-400">${UI.esc(viz.viz_type.replace('_', ' '))} · ${(spec.nodes || []).length} nodes · ${(spec.edges || []).length} edges</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button id="viz-mmd" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">Mermaid</button>
            <button id="viz-png" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">PNG</button>
            <button id="viz-svg" class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700">SVG</button>
          </div>
        </div>
        ${spec.description ? `<p class="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">${UI.esc(spec.description)}</p>` : ''}
        <p class="mt-2 text-xs text-slate-400">Scroll to zoom · drag to pan · click any node for its explanation</p>`;

      if (!spec.nodes || !spec.nodes.length) { canvas.innerHTML = UI.error('This diagram has no nodes.'); return; }

      canvas.innerHTML = '';
      const strategy = meta ? meta[2] : 'graph';
      try {
        if (strategy === 'flowchart') {
          Charts.renderFlowchart(canvas, spec, { height: 560, onNodeClick: (n) => this.showNode(n) });
        } else if (strategy === 'tree') {
          Charts.renderTree(canvas, spec, { height: 560, onNodeClick: (n) => this.showNode(n) });
        } else {
          Charts.renderGraph(canvas, spec, { height: 560, onNodeClick: (n) => this.showNode(n) });
        }
      } catch (e) { canvas.innerHTML = UI.error(e.message); return; }

      document.getElementById('viz-png').onclick = () => Charts.exportElement(canvas, viz.viz_type || 'diagram', 'png');
      document.getElementById('viz-svg').onclick = () => Charts.exportElement(canvas, viz.viz_type || 'diagram', 'svg');
      document.getElementById('viz-mmd').onclick = () => {
        const root = UI.modal({
          title: `${viz.title} — Mermaid Diagram`,
          size: 'xl',
          body: `<div class="prose-study">${UI.markdown('```mermaid\n' + mermaidCode + '\n```')}</div>
            <pre class="mt-3 max-h-48 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-200">${UI.esc(mermaidCode)}</pre>`,
          actions: [
            { label: 'Copy Mermaid', onClick: () => { if (navigator.clipboard) navigator.clipboard.writeText(mermaidCode).then(() => UI.toast('Mermaid code copied.', 'success')).catch(() => {}); return false; } },
            { label: 'Close', primary: true },
          ],
        });
        UI.renderMermaid(root);
      };
    },

    _toMermaid(viz) {
      const spec = viz.spec || {};
      const lines = [viz.viz_type === 'process' || viz.viz_type === 'hierarchy' ? 'flowchart LR' : 'flowchart TD'];
      const map = {};
      (spec.nodes || []).forEach((n, i) => {
        const id = String(n.id || `n${i + 1}`).replace(/[^A-Za-z0-9_]/g, '_');
        map[n.id] = id;
        const lbl = String(n.label || id).replace(/"/g, "'");
        const t = (n.type || '').toLowerCase();
        if (t === 'start' || t === 'end') lines.push(`    ${id}(["${lbl}"])`);
        else if (t === 'decision') lines.push(`    ${id}{"${lbl}"}`);
        else lines.push(`    ${id}["${lbl}"]`);
      });
      (spec.edges || []).forEach((e) => {
        const s = map[e.source], t = map[e.target];
        if (!s || !t) return;
        const lbl = e.label ? `|"${String(e.label).replace(/"/g, "'")}"|` : '';
        lines.push(`    ${s} -->${lbl} ${t}`);
      });
      return lines.join('\n');
    },

    showNode(node) {
      UI.modal({
        title: node.label || 'Concept',
        size: 'md',
        body: `
          <div class="space-y-2 text-sm">
            ${node.level ? `<p class="text-xs text-slate-400">Level: ${UI.esc(node.level)}</p>` : ''}
            ${node.group ? `<p class="text-xs text-slate-400">Group: ${UI.esc(node.group)}</p>` : ''}
            <p class="prose-study">${UI.esc(node.explanation || 'No explanation available for this node.')}</p>
            ${node.page ? `<p class="text-xs text-slate-400">Source: page ${node.page}</p>` : ''}
          </div>`,
        actions: [{ label: 'Close', primary: true }],
      });
    },

    async remove(vizId, app) {
      const ok = await UI.confirm('Delete this diagram?', { danger: true, confirmLabel: 'Delete' });
      if (!ok) return;
      try {
        await Api.deleteVisualization(vizId);
        UI.toast('Diagram deleted.', 'success');
        document.getElementById('viz-canvas').innerHTML = UI.empty({ icon: 'viz', title: 'No diagram selected' });
        document.getElementById('viz-header').innerHTML = '';
        this.loadList(app);
      } catch (err) { app.handleError(err); }
    },
  };
})();
