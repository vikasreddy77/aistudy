/* ==========================================================================
   D3.js visualizations: force graphs, hierarchies, line & bar charts.
   All renderers return the created <svg> so it can be exported.
   ========================================================================== */
(function () {
  'use strict';

  const PALETTE = ['#6366f1', '#0ea5e9', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#14b8a6', '#f97316', '#3b82f6'];

  function colorFor(key) {
    if (!key) return '#6366f1';
    let hash = 0;
    for (let i = 0; i < key.length; i++) hash = (hash * 31 + key.charCodeAt(i)) % 997;
    return PALETTE[hash % PALETTE.length];
  }

  const Charts = {
    /* ---------------------------------------------------------------- */
    /* Layered Flowchart (boxes, diamonds, pills, arrowheads, cycles)    */
    /* ---------------------------------------------------------------- */
    renderFlowchart(el, spec, options = {}) {
      const nodes = (spec.nodes || []).map((n) => Object.assign({}, n));
      const edges = (spec.edges || []).map((e) => Object.assign({}, e));
      if (!nodes.length) { el.innerHTML = ''; return null; }

      const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
      const outMap = {};
      const inDeg = {};
      nodes.forEach((n) => { outMap[n.id] = []; inDeg[n.id] = 0; });
      const validEdges = edges.filter((e) => byId[e.source] && byId[e.target] && e.source !== e.target);
      validEdges.forEach((e) => {
        outMap[e.source].push(e.target);
        inDeg[e.target] = (inDeg[e.target] || 0) + 1;
      });

      // Cycle-safe BFS layering from start / zero-indegree nodes
      const level = {};
      const starts = nodes.filter((n) => (n.type || '').toLowerCase() === 'start' || inDeg[n.id] === 0);
      const queue = (starts.length ? starts : [nodes[0]]).map((n) => n.id);
      queue.forEach((id) => { level[id] = 0; });
      const visited = new Set(queue);
      while (queue.length) {
        const cur = queue.shift();
        for (const nxt of (outMap[cur] || [])) {
          if (!visited.has(nxt)) {
            visited.add(nxt);
            level[nxt] = (level[cur] || 0) + 1;
            queue.push(nxt);
          }
        }
      }
      // Assign any unreachable/remaining nodes
      nodes.forEach((n) => {
        if (level[n.id] === undefined) level[n.id] = 0;
      });

      const layers = {};
      nodes.forEach((n) => {
        const l = level[n.id];
        (layers[l] = layers[l] || []).push(n);
      });
      const layerKeys = Object.keys(layers).map(Number).sort((a, b) => a - b);

      const nodeW = 190;
      const nodeH = 56;
      const decH = 74;
      const colGap = 240;
      const rowGap = 112;
      const maxPerLayer = Math.max(...layerKeys.map((k) => layers[k].length), 1);
      const contentW = Math.max(el.clientWidth || 800, maxPerLayer * colGap + 120);
      const contentH = Math.max(options.height || 560, layerKeys.length * rowGap + 110);

      const pos = {};
      layerKeys.forEach((k, li) => {
        const row = layers[k];
        const totalRowW = (row.length - 1) * colGap;
        const startX = contentW / 2 - totalRowW / 2;
        const y = 70 + li * rowGap;
        row.forEach((n, idx) => {
          const isDec = (n.type || '').toLowerCase() === 'decision';
          pos[n.id] = { x: startX + idx * colGap, y, w: nodeW, h: isDec ? decH : nodeH, isDec };
        });
      });

      el.innerHTML = '';
      const dark = document.documentElement.classList.contains('dark');
      const viewW = el.clientWidth || 800;
      const viewH = options.height || 560;
      const svg = d3.select(el).append('svg')
        .attr('class', 'graph-svg')
        .attr('viewBox', [0, 0, viewW, viewH])
        .attr('height', viewH);

      const defs = svg.append('defs');
      defs.append('marker')
        .attr('id', 'fc-arrow').attr('viewBox', '0 -5 10 10').attr('refX', 9).attr('refY', 0)
        .attr('markerWidth', 7).attr('markerHeight', 7).attr('orient', 'auto')
        .append('path').attr('d', 'M0,-4.5L9.5,0L0,4.5Z').attr('fill', dark ? '#94a3b8' : '#64748b');

      const root = svg.append('g');
      const zoom = d3.zoom().scaleExtent([0.25, 3]).on('zoom', (e) => root.attr('transform', e.transform));
      svg.call(zoom);

      // Fit diagram into viewport nicely
      const fitScale = Math.min(1, Math.min(viewW / contentW, viewH / contentH) * 0.94);
      const tx = (viewW - contentW * fitScale) / 2;
      const ty = Math.max(8, (viewH - contentH * fitScale) / 2);
      svg.call(zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(fitScale));

      const edgeG = root.append('g');
      const labelG = root.append('g');
      const nodeG = root.append('g');

      validEdges.forEach((e) => {
        const s = pos[e.source];
        const t = pos[e.target];
        const isBack = level[e.target] <= level[e.source];
        let dPath, lx, ly;
        if (isBack) {
          // Route loop/back-edge cleanly around the right side
          const offX = Math.max(s.x, t.x) + Math.max(s.w, t.w) / 2 + 52;
          const sx = s.x + s.w / 2;
          const sy = s.y;
          const txp = t.x + t.w / 2;
          const typ = t.y;
          dPath = `M ${sx} ${sy} C ${offX} ${sy}, ${offX} ${typ}, ${txp + 2} ${typ}`;
          lx = offX - 8;
          ly = (sy + typ) / 2;
        } else if (Math.abs(s.x - t.x) < 10) {
          const sy = s.y + s.h / 2;
          const typ = t.y - t.h / 2 - 2;
          dPath = `M ${s.x} ${sy} L ${t.x} ${typ}`;
          lx = s.x;
          ly = (sy + typ) / 2;
        } else {
          const sy = s.y + s.h / 2;
          const typ = t.y - t.h / 2 - 2;
          const midY = (sy + typ) / 2;
          dPath = `M ${s.x} ${sy} C ${s.x} ${midY}, ${t.x} ${midY}, ${t.x} ${typ}`;
          lx = (s.x + t.x) / 2;
          ly = midY;
        }

        edgeG.append('path')
          .attr('d', dPath)
          .attr('fill', 'none')
          .attr('stroke', isBack ? '#f59e0b' : (dark ? '#64748b' : '#94a3b8'))
          .attr('stroke-width', 1.9)
          .attr('stroke-dasharray', isBack ? '5 4' : null)
          .attr('marker-end', 'url(#fc-arrow)');

        if (e.label) {
          const shortLbl = String(e.label).length > 22 ? String(e.label).slice(0, 20) + '…' : String(e.label);
          const pillW = Math.max(36, shortLbl.length * 6.4 + 14);
          const lg = labelG.append('g').attr('transform', `translate(${lx},${ly})`);
          lg.append('rect').attr('class', 'fc-edge-bg')
            .attr('x', -pillW / 2).attr('y', -10).attr('width', pillW).attr('height', 20).attr('rx', 10);
          lg.append('text').attr('class', 'edge-label')
            .attr('text-anchor', 'middle').attr('dy', 3.5).text(shortLbl);
        }
      });

      const wrapText = (text, maxChars = 22) => {
        const words = String(text || '').split(/\s+/);
        const lines = [];
        let cur = '';
        words.forEach((w) => {
          if ((cur + ' ' + w).trim().length <= maxChars) cur = (cur + ' ' + w).trim();
          else { if (cur) lines.push(cur); cur = w; }
        });
        if (cur) lines.push(cur);
        return lines.slice(0, 2);
      };

      nodes.forEach((n) => {
        const p = pos[n.id];
        const t = (n.type || '').toLowerCase();
        const isStart = t === 'start';
        const isEnd = t === 'end';
        const isDec = p.isDec;

        let fill, stroke, textFill;
        if (isStart) {
          fill = dark ? '#065f46' : '#d1fae5'; stroke = '#10b981'; textFill = dark ? '#ecfdf5' : '#064e3b';
        } else if (isEnd) {
          fill = dark ? '#312e81' : '#e0e7ff'; stroke = '#6366f1'; textFill = dark ? '#eef2ff' : '#312e81';
        } else if (isDec) {
          fill = dark ? '#78350f' : '#fef3c7'; stroke = '#f59e0b'; textFill = dark ? '#fffbeb' : '#78350f';
        } else {
          fill = dark ? '#1e293b' : '#ffffff'; stroke = dark ? '#475569' : '#6366f1'; textFill = dark ? '#f1f5f9' : '#0f172a';
        }

        const g = nodeG.append('g').attr('class', 'fc-node').attr('transform', `translate(${p.x},${p.y})`);
        if (isDec) {
          const hw = p.w / 2 + 6;
          const hh = p.h / 2;
          g.append('polygon')
            .attr('points', `0,${-hh} ${hw},0 0,${hh} ${-hw},0`)
            .attr('fill', fill).attr('stroke', stroke).attr('stroke-width', 2);
        } else if (isStart || isEnd) {
          g.append('rect')
            .attr('x', -p.w / 2).attr('y', -p.h / 2).attr('width', p.w).attr('height', p.h)
            .attr('rx', p.h / 2).attr('fill', fill).attr('stroke', stroke).attr('stroke-width', 2);
        } else {
          g.append('rect')
            .attr('x', -p.w / 2).attr('y', -p.h / 2).attr('width', p.w).attr('height', p.h)
            .attr('rx', 10).attr('fill', fill).attr('stroke', stroke).attr('stroke-width', 1.8);
        }

        const lines = wrapText(n.label, isDec ? 18 : 24);
        const startY = lines.length === 2 ? -5 : 4;
        lines.forEach((line, idx) => {
          g.append('text').attr('class', 'fc-label')
            .attr('text-anchor', 'middle').attr('fill', textFill)
            .attr('y', startY + idx * 15).text(line);
        });
        g.append('title').text(n.label + (n.explanation ? `\n\n${n.explanation}` : ''));
        if (options.onNodeClick) g.on('click', (e) => { e.stopPropagation(); options.onNodeClick(n); });
      });

      return svg.node();
    },

    /* ---------------------------------------------------------------- */
    /* Force-directed graph (mind map, concept map, knowledge graph)     */
    /* ---------------------------------------------------------------- */
    renderGraph(el, spec, options = {}) {
      const width = el.clientWidth || 800;
      const height = options.height || 520;
      const nodes = (spec.nodes || []).map((n) => Object.assign({}, n));
      const links = (spec.edges || []).map((e) => Object.assign({}, e));
      if (!nodes.length) { el.innerHTML = ''; return null; }

      el.innerHTML = '';
      const svg = d3.select(el).append('svg')
        .attr('class', 'graph-svg')
        .attr('viewBox', [0, 0, width, height])
        .attr('height', height);

      const defs = svg.append('defs');
      defs.append('marker')
        .attr('id', 'arrow').attr('viewBox', '0 -5 10 10').attr('refX', 24).attr('refY', 0)
        .attr('markerWidth', 6).attr('markerHeight', 6).attr('orient', 'auto')
        .append('path').attr('d', 'M0,-5L10,0L0,5').attr('fill', '#94a3b8').attr('opacity', 0.75);

      const root = svg.append('g');
      svg.call(d3.zoom().scaleExtent([0.2, 4]).on('zoom', (event) => root.attr('transform', event.transform)));

      const simulation = d3.forceSimulation(nodes)
        .force('link', d3.forceLink(links).id((d) => d.id).distance(options.linkDistance || 120).strength(0.5))
        .force('charge', d3.forceManyBody().strength(options.charge || -380))
        .force('center', d3.forceCenter(width / 2, height / 2))
        .force('collide', d3.forceCollide().radius((d) => this._radius(d) + 18));

      const link = root.append('g').selectAll('line').data(links).join('line')
        .attr('class', 'link-line').attr('stroke-width', 1.6).attr('marker-end', 'url(#arrow)');

      const edgeLabel = root.append('g').selectAll('text').data(links.filter((l) => l.label)).join('text')
        .attr('class', 'edge-label').attr('text-anchor', 'middle').text((d) => d.label);

      const node = root.append('g').selectAll('g').data(nodes).join('g')
        .style('cursor', options.onNodeClick ? 'pointer' : 'default')
        .call(d3.drag()
          .on('start', (event, d) => { if (!event.active) simulation.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
          .on('drag', (event, d) => { d.fx = event.x; d.fy = event.y; })
          .on('end', (event, d) => { if (!event.active) simulation.alphaTarget(0); d.fx = null; d.fy = null; }));

      node.append('circle')
        .attr('r', (d) => this._radius(d))
        .attr('fill', (d) => colorFor(d.group || d.level || d.label))
        .attr('fill-opacity', 0.92)
        .attr('stroke', '#fff').attr('stroke-width', 1.8);

      node.append('text')
        .attr('class', 'node-label')
        .attr('text-anchor', 'middle')
        .attr('dy', (d) => this._radius(d) + 13)
        .text((d) => (d.label || '').length > 28 ? d.label.slice(0, 26) + '…' : d.label);

      node.append('title').text((d) => d.label + (d.explanation ? `\n${d.explanation}` : ''));

      if (options.onNodeClick) {
        node.on('click', (event, d) => { event.stopPropagation(); options.onNodeClick(d); });
      }

      simulation.on('tick', () => {
        link.attr('x1', (d) => d.source.x).attr('y1', (d) => d.source.y)
          .attr('x2', (d) => d.target.x).attr('y2', (d) => d.target.y);
        edgeLabel.attr('x', (d) => (d.source.x + d.target.x) / 2).attr('y', (d) => (d.source.y + d.target.y) / 2 - 4);
        node.attr('transform', (d) => `translate(${d.x},${d.y})`);
      });

      el._simulation = simulation;
      return svg.node();
    },

    _radius(d) {
      if (d.level === 'main') return 22;
      if (d.level === 'sub') return 14;
      const base = 10 + Math.min(8, (String(d.label || '').length) / 6);
      return base;
    },

    /* ---------------------------------------------------------------- */
    /* Hierarchical tree (cycle-safe)                                    */
    /* ---------------------------------------------------------------- */
    renderTree(el, spec, options = {}) {
      const width = el.clientWidth || 800;
      const height = options.height || 520;
      const nodes = spec.nodes || [];
      const edges = spec.edges || [];
      if (!nodes.length) { el.innerHTML = ''; return null; }

      const childrenOf = {};
      const hasParent = new Set();
      edges.forEach((e) => { (childrenOf[e.source] = childrenOf[e.source] || []).push(e.target); hasParent.add(e.target); });
      const roots = nodes.filter((n) => !hasParent.has(n.id)).map((n) => n.id);
      const rootId = roots[0] || nodes[0].id;
      const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));

      const seen = new Set();
      const build = (id, depth) => {
        seen.add(id);
        const kids = (childrenOf[id] || [])
          .filter((c) => !seen.has(c) && byId[c] && depth < 8)
          .map((c) => build(c, depth + 1));
        return { name: byId[id] ? byId[id].label : id, id, children: kids };
      };
      const data = build(rootId, 0);
      // Attach any disconnected nodes under the root so nothing disappears
      nodes.forEach((n) => {
        if (!seen.has(n.id)) data.children.push({ name: n.label, id: n.id, children: [] });
      });

      el.innerHTML = '';
      const svg = d3.select(el).append('svg').attr('class', 'graph-svg').attr('height', height).attr('viewBox', [0, 0, width, height]);
      const root = svg.append('g');
      svg.call(d3.zoom().scaleExtent([0.2, 4]).on('zoom', (e) => root.attr('transform', e.transform)));

      const tree = d3.tree().size([height - 60, width - 260]);
      const hierarchy = d3.hierarchy(data);
      tree(hierarchy);
      root.attr('transform', 'translate(130,30)');

      root.append('g').selectAll('path').data(hierarchy.links()).join('path')
        .attr('fill', 'none').attr('stroke', '#94a3b8').attr('stroke-opacity', 0.65).attr('stroke-width', 1.6)
        .attr('d', d3.linkHorizontal().x((d) => d.y).y((d) => d.x));

      const g = root.append('g').selectAll('g').data(hierarchy.descendants()).join('g')
        .attr('transform', (d) => `translate(${d.y},${d.x})`)
        .style('cursor', options.onNodeClick ? 'pointer' : 'default');
      g.append('circle').attr('r', (d) => (d.depth === 0 ? 9 : 6)).attr('fill', (d) => colorFor(d.data.name));
      g.append('text').attr('class', 'node-label').attr('dy', 4).attr('x', (d) => (d.children && d.children.length ? -12 : 12))
        .attr('text-anchor', (d) => (d.children && d.children.length ? 'end' : 'start'))
        .text((d) => d.data.name.length > 32 ? d.data.name.slice(0, 30) + '…' : d.data.name);
      if (options.onNodeClick) g.on('click', (e, d) => options.onNodeClick(byId[d.data.id] || d.data));

      return svg.node();
    },

    /* ---------------------------------------------------------------- */
    /* Line chart (quiz score history)                                   */
    /* ---------------------------------------------------------------- */
    renderLine(el, points, options = {}) {
      const width = el.clientWidth || 600;
      const height = options.height || 220;
      el.innerHTML = '';
      if (!points || !points.length) { el.innerHTML = `<p class="py-10 text-center text-sm text-slate-400">No score history yet.</p>`; return null; }

      const margin = { top: 16, right: 16, bottom: 34, left: 36 };
      const svg = d3.select(el).append('svg').attr('class', 'graph-svg').attr('height', height).attr('viewBox', [0, 0, width, height]);
      const x = d3.scalePoint().domain(points.map((_, i) => i)).range([margin.left, width - margin.right]);
      const y = d3.scaleLinear().domain([0, 100]).range([height - margin.bottom, margin.top]);

      svg.append('g').attr('transform', `translate(0,${height - margin.bottom})`)
        .call(d3.axisBottom(x).tickFormat((i) => points[i].label).tickValues(x.domain().filter((i) => i % Math.ceil(points.length / 8) === 0 || i === points.length - 1)))
        .attr('font-size', 10).attr('color', '#94a3b8');
      svg.append('g').attr('transform', `translate(${margin.left},0)`)
        .call(d3.axisLeft(y).ticks(5).tickFormat((d) => `${d}%`)).attr('font-size', 10).attr('color', '#94a3b8');

      const line = d3.line().x((_, i) => x(i)).y((d) => y(d.value)).curve(d3.curveMonotoneX);
      svg.append('path').datum(points).attr('fill', 'none').attr('stroke', '#6366f1').attr('stroke-width', 2.5).attr('d', line);
      svg.selectAll('circle').data(points).join('circle')
        .attr('cx', (_, i) => x(i)).attr('cy', (d) => y(d.value)).attr('r', 3.5)
        .attr('fill', '#6366f1').append('title').text((d) => `${d.label}: ${d.value}%`);
      return svg.node();
    },

    /* ---------------------------------------------------------------- */
    /* Bar chart (topic accuracy)                                        */
    /* ---------------------------------------------------------------- */
    renderBars(el, items, options = {}) {
      const width = el.clientWidth || 600;
      const height = options.height || 240;
      el.innerHTML = '';
      if (!items || !items.length) { el.innerHTML = `<p class="py-10 text-center text-sm text-slate-400">${UI.esc(options.emptyMessage || 'No data yet.')}</p>`; return null; }

      const margin = { top: 16, right: 16, bottom: 60, left: 36 };
      const svg = d3.select(el).append('svg').attr('class', 'graph-svg').attr('height', height).attr('viewBox', [0, 0, width, height]);
      const x = d3.scaleBand().domain(items.map((d) => d.label)).range([margin.left, width - margin.right]).padding(0.25);
      const y = d3.scaleLinear().domain([0, 100]).range([height - margin.bottom, margin.top]);

      svg.append('g').attr('transform', `translate(0,${height - margin.bottom})`)
        .call(d3.axisBottom(x)).selectAll('text')
        .attr('transform', 'rotate(-30)').attr('text-anchor', 'end').attr('font-size', 10);
      svg.append('g').attr('transform', `translate(${margin.left},0)`)
        .call(d3.axisLeft(y).ticks(5).tickFormat((d) => `${d}%`)).attr('font-size', 10);

      svg.selectAll('rect').data(items).join('rect')
        .attr('x', (d) => x(d.label)).attr('y', (d) => y(d.value))
        .attr('width', x.bandwidth()).attr('height', (d) => height - margin.bottom - y(d.value))
        .attr('rx', 4)
        .attr('fill', (d) => d.value < 60 ? '#f59e0b' : (d.value >= 80 ? '#10b981' : '#6366f1'))
        .append('title').text((d) => `${d.label}: ${d.value}%`);
      return svg.node();
    },

    /* ---------------------------------------------------------------- */
    /* Export PNG / SVG                                                  */
    /* ---------------------------------------------------------------- */
    exportElement(el, filename, format = 'png') {
      const svg = el.querySelector('svg');
      if (!svg) { UI.toast('Nothing to export yet.', 'warning'); return; }
      const clone = svg.cloneNode(true);
      clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
      const width = svg.viewBox.baseVal.width || svg.clientWidth;
      const height = svg.viewBox.baseVal.height || svg.clientHeight;
      const dark = document.documentElement.classList.contains('dark');
      const bg = dark ? '#0f172a' : '#ffffff';
      const styles = `<style>text{font-family:Inter,system-ui,sans-serif;}.node-label{fill:${dark ? '#e2e8f0' : '#0f172a'};}.edge-label{fill:${dark ? '#cbd5e1' : '#475569'};font-size:9px;font-weight:600;}.fc-label{font-size:12px;font-weight:600;}.fc-edge-bg{fill:${dark ? '#0f172a' : '#f8fafc'};stroke:${dark ? '#334155' : '#e2e8f0'};stroke-width:1;}.link-line{stroke:${dark ? '#475569' : '#94a3b8'};}</style>`;
      clone.insertAdjacentHTML('afterbegin', styles);

      const data = new XMLSerializer().serializeToString(clone);
      if (format === 'svg') {
        this._download(new Blob([data], { type: 'image/svg+xml' }), `${filename}.svg`);
        return;
      }
      const img = new Image();
      const svg64 = btoa(unescape(encodeURIComponent(data)));
      img.onload = () => {
        const canvas = document.createElement('canvas');
        const scale = 2;
        canvas.width = width * scale; canvas.height = height * scale;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = bg; ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.scale(scale, scale);
        ctx.drawImage(img, 0, 0, width, height);
        canvas.toBlob((blob) => this._download(blob, `${filename}.png`), 'image/png');
      };
      img.onerror = () => UI.toast('Could not export the image.', 'error');
      img.src = `data:image/svg+xml;base64,${svg64}`;
    },

    _download(blob, name) {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = name;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      UI.toast(`Exported ${name}`, 'success');
    },
  };

  window.Charts = Charts;
})();
