/* Folioview — sector / currency donut + legend toggle. */
(function () {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';
  /* Hex twins of --chart-1..6 (canvas/SVG-safe, never oklch). */
  var PALETTE = ['#f16935', '#e7c9b8', '#56b4e9', '#7fb09a', '#cc79a7', '#e69f00'];

  var state = { data: null, mode: 'sector', container: null };

  function drawDonut() {
    if (!state.container || !state.data) {
      return;
    }
    var series = state.data[state.mode];
    var slices = (series && series.slices) || [];
    state.container.textContent = '';
    if (!slices.length) {
      var empty = document.createElement('p');
      empty.className = 'chart__fallback';
      empty.textContent = 'No valued holdings to allocate yet.';
      state.container.appendChild(empty);
      return;
    }

    var size = 180;
    var stroke = 26;
    var radius = (size - stroke) / 2;
    var circumference = 2 * Math.PI * radius;
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + size + ' ' + size);
    svg.setAttribute('width', size);
    svg.setAttribute('height', size);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', series.slices.map(function (slice) {
      return slice.label + ' ' + Math.round((slice.weight || 0) * 100) + '%';
    }).join(', '));

    var track = document.createElementNS(NS, 'circle');
    track.setAttribute('cx', size / 2);
    track.setAttribute('cy', size / 2);
    track.setAttribute('r', radius);
    track.setAttribute('fill', 'none');
    track.setAttribute('stroke', '#27201e');
    track.setAttribute('stroke-width', stroke);
    svg.appendChild(track);

    var offset = 0;
    slices.forEach(function (slice, index) {
      var fraction = Math.max(0, Math.min(1, Number(slice.weight) || 0));
      if (fraction <= 0) {
        return;
      }
      var arc = document.createElementNS(NS, 'circle');
      arc.setAttribute('cx', size / 2);
      arc.setAttribute('cy', size / 2);
      arc.setAttribute('r', radius);
      arc.setAttribute('fill', 'none');
      arc.setAttribute('stroke', PALETTE[index % PALETTE.length]);
      arc.setAttribute('stroke-width', stroke);
      arc.setAttribute('stroke-dasharray', (fraction * circumference).toFixed(2) + ' ' + circumference.toFixed(2));
      arc.setAttribute('stroke-dashoffset', (-offset * circumference).toFixed(2));
      arc.setAttribute('transform', 'rotate(-90 ' + size / 2 + ' ' + size / 2 + ')');
      svg.appendChild(arc);
      offset += fraction;
    });

    state.container.appendChild(svg);
  }

  function setMode(mode) {
    state.mode = mode;
    document.querySelectorAll('[data-legend-block]').forEach(function (block) {
      block.hidden = block.getAttribute('data-legend-block') !== mode;
    });
    document.querySelectorAll('.segmented__btn').forEach(function (button) {
      var active = button.getAttribute('data-mode') === mode;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    drawDonut();
  }

  function init() {
    var script = document.getElementById('allocation-data');
    state.container = document.getElementById('allocation-donut');
    if (!script || !state.container) {
      return;
    }
    try {
      state.data = JSON.parse(script.textContent || '{}');
    } catch (error) {
      state.data = null;
    }
    if (!state.data) {
      return;
    }
    document.querySelectorAll('.segmented__btn').forEach(function (button) {
      button.addEventListener('click', function () {
        setMode(button.getAttribute('data-mode') || 'sector');
      });
    });
    drawDonut();
    window.addEventListener('resize', function () {
      window.clearTimeout(state.resizeTimer);
      state.resizeTimer = window.setTimeout(drawDonut, 150);
    });
  }

  window.FolioviewAllocation = { init: init, setMode: setMode };
})();
