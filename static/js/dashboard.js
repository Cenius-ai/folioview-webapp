/* Folioview — dashboard controller: chart + allocation wiring. */
(function () {
  'use strict';

  function readJson(id) {
    var node = document.getElementById(id);
    if (!node) {
      return null;
    }
    try {
      return JSON.parse(node.textContent || 'null');
    } catch (error) {
      return null;
    }
  }

  function initChart() {
    var container = document.getElementById('performance-chart');
    var series = readJson('performance-data');
    if (!container || !Array.isArray(series)) {
      return;
    }
    window.FolioviewChart.render(container, series);
    window.addEventListener('resize', function () {
      window.clearTimeout(container.dataset.timer);
      var timer = window.setTimeout(function () {
        window.FolioviewChart.render(container, series);
      }, 160);
      container.dataset.timer = timer;
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initChart();
    if (window.FolioviewAllocation) {
      window.FolioviewAllocation.init();
    }
  });
})();
