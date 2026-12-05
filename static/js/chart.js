/* Folioview — dependency-free SVG performance chart.
   Colours are hex (never CSS custom properties) so they render everywhere. */
(function () {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';
  var COLORS = {
    value: '#f16935',
    invested: '#8d827e',
    grid: '#342c2a',
    axis: '#a69c9a',
    guide: '#4a3f3c'
  };

  function el(name, attrs) {
    var node = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (key) {
      node.setAttribute(key, attrs[key]);
    });
    return node;
  }

  function usd(value) {
    var number = Number(value);
    if (!isFinite(number)) {
      return '—';
    }
    var rounded = Math.round(number * 100) / 100;
    return '$' + rounded.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function compactUsd(value) {
    var number = Number(value);
    if (!isFinite(number)) {
      return '—';
    }
    if (Math.abs(number) >= 1000000) {
      return '$' + (number / 1000000).toFixed(1) + 'M';
    }
    if (Math.abs(number) >= 1000) {
      return '$' + Math.round(number / 1000) + 'K';
    }
    return '$' + Math.round(number);
  }

  function shortDate(iso) {
    var parts = String(iso || '').split('-');
    if (parts.length !== 3) {
      return String(iso || '');
    }
    var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    var monthIndex = parseInt(parts[1], 10) - 1;
    return parseInt(parts[2], 10) + ' ' + (months[monthIndex] || '');
  }

  function longDate(iso) {
    var parts = String(iso || '').split('-');
    if (parts.length !== 3) {
      return String(iso || '');
    }
    var months = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
      'August', 'September', 'October', 'November', 'December'];
    var monthIndex = parseInt(parts[1], 10) - 1;
    return parseInt(parts[2], 10) + ' ' + (months[monthIndex] || '') + ' ' + parts[0];
  }

  function render(container, series) {
    if (!container) {
      return;
    }
    container.textContent = '';
    if (!Array.isArray(series) || series.length < 2) {
      var note = document.createElement('p');
      note.className = 'chart__fallback';
      note.textContent = 'Not enough price history to draw a chart yet.';
      container.appendChild(note);
      return;
    }

    var width = Math.max(container.clientWidth || 760, 300);
    var height = Math.max(220, Math.min(360, Math.round(width * 0.4)));
    var pad = { top: 18, right: 16, bottom: 34, left: 62 };

    var values = series.map(function (point) { return Number(point.value_usd) || 0; });
    var invested = series.map(function (point) { return Number(point.invested_usd) || 0; });
    var all = values.concat(invested);
    var min = Math.min.apply(null, all);
    var max = Math.max.apply(null, all);
    if (max === min) {
      max = min + 1;
    }
    var span = max - min;
    min = Math.max(0, min - span * 0.08);
    max = max + span * 0.08;

    var plotWidth = Math.max(width - pad.left - pad.right, 60);
    var plotHeight = Math.max(height - pad.top - pad.bottom, 60);
    var stepX = plotWidth / (series.length - 1);

    function scaleX(index) {
      return pad.left + stepX * index;
    }

    function scaleY(value) {
      return pad.top + plotHeight - ((value - min) / (max - min)) * plotHeight;
    }

    var svg = el('svg', {
      viewBox: '0 0 ' + width + ' ' + height,
      width: '100%',
      height: height,
      role: 'img',
      'aria-label': 'Portfolio value over the last ' + series.length + ' days, currently ' + usd(values[values.length - 1])
    });

    var ticks = 4;
    for (var i = 0; i <= ticks; i += 1) {
      var tickValue = min + ((max - min) / ticks) * i;
      var y = scaleY(tickValue);
      svg.appendChild(el('line', {
        x1: pad.left, y1: y, x2: width - pad.right, y2: y,
        stroke: COLORS.grid, 'stroke-width': 1
      }));
      var label = el('text', {
        x: pad.left - 10, y: y + 4, 'text-anchor': 'end',
        fill: COLORS.axis, 'font-size': 12, 'font-family': 'Work Sans, sans-serif'
      });
      label.textContent = compactUsd(tickValue);
      svg.appendChild(label);
    }

    var labelCount = width < 520 ? 3 : 5;
    for (var j = 0; j < labelCount; j += 1) {
      var index = Math.round(((series.length - 1) / (labelCount - 1)) * j);
      var anchor = j === 0 ? 'start' : (j === labelCount - 1 ? 'end' : 'middle');
      var xLabel = el('text', {
        x: scaleX(index), y: height - 10, 'text-anchor': anchor,
        fill: COLORS.axis, 'font-size': 12, 'font-family': 'Work Sans, sans-serif'
      });
      xLabel.textContent = shortDate(series[index].date);
      svg.appendChild(xLabel);
    }

    function pathFor(data) {
      return data.map(function (value, index) {
        return (index === 0 ? 'M' : 'L') + scaleX(index).toFixed(2) + ' ' + scaleY(value).toFixed(2);
      }).join(' ');
    }

    var areaPath = pathFor(values)
      + ' L' + scaleX(series.length - 1).toFixed(2) + ' ' + (pad.top + plotHeight)
      + ' L' + scaleX(0).toFixed(2) + ' ' + (pad.top + plotHeight) + ' Z';
    svg.appendChild(el('path', { d: areaPath, fill: COLORS.value, 'fill-opacity': 0.12, stroke: 'none' }));
    svg.appendChild(el('path', {
      d: pathFor(invested), fill: 'none', stroke: COLORS.invested,
      'stroke-width': 1.5, 'stroke-dasharray': '5 5'
    }));
    svg.appendChild(el('path', {
      d: pathFor(values), fill: 'none', stroke: COLORS.value,
      'stroke-width': 2.5, 'stroke-linejoin': 'round', 'stroke-linecap': 'round'
    }));

    var guide = el('line', {
      x1: 0, y1: pad.top, x2: 0, y2: pad.top + plotHeight,
      stroke: COLORS.guide, 'stroke-width': 1, opacity: 0
    });
    var dot = el('circle', { cx: 0, cy: 0, r: 4.5, fill: COLORS.value, opacity: 0 });
    svg.appendChild(guide);
    svg.appendChild(dot);

    var overlay = el('rect', {
      x: pad.left, y: pad.top, width: plotWidth, height: plotHeight,
      fill: 'transparent', style: 'cursor:crosshair'
    });
    svg.appendChild(overlay);

    var tooltip = document.createElement('div');
    tooltip.className = 'chart__tooltip';
    tooltip.setAttribute('role', 'status');
    tooltip.hidden = true;
    container.appendChild(tooltip);
    container.appendChild(svg);

    function showPoint(index) {
      var clamped = Math.max(0, Math.min(series.length - 1, index));
      var point = series[clamped];
      var x = scaleX(clamped);
      var y = scaleY(values[clamped]);
      guide.setAttribute('x1', x);
      guide.setAttribute('x2', x);
      guide.setAttribute('opacity', 1);
      dot.setAttribute('cx', x);
      dot.setAttribute('cy', y);
      dot.setAttribute('opacity', 1);
      tooltip.hidden = false;
      tooltip.textContent = longDate(point.date) + ' · ' + usd(point.value_usd);
      var offset = Math.min(Math.max(x - 70, 0), Math.max(width - 170, 0));
      tooltip.style.left = offset + 'px';
      tooltip.style.top = Math.max(y - 46, 0) + 'px';
    }

    function hidePoint() {
      guide.setAttribute('opacity', 0);
      dot.setAttribute('opacity', 0);
      tooltip.hidden = true;
    }

    overlay.addEventListener('mousemove', function (event) {
      var rect = svg.getBoundingClientRect();
      var scale = width / rect.width;
      var localX = (event.clientX - rect.left) * scale;
      showPoint(Math.round((localX - pad.left) / stepX));
    });
    overlay.addEventListener('mouseleave', hidePoint);
    overlay.addEventListener('touchstart', function (event) {
      if (!event.touches.length) {
        return;
      }
      var rect = svg.getBoundingClientRect();
      var scale = width / rect.width;
      var localX = (event.touches[0].clientX - rect.left) * scale;
      showPoint(Math.round((localX - pad.left) / stepX));
    }, { passive: true });
    overlay.addEventListener('touchend', hidePoint);
  }

  window.FolioviewChart = { render: render };
})();
