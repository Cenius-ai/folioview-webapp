/* Folioview — shared shell behaviour: busy buttons, double-submit guard. */
(function () {
  'use strict';

  function lockForm(form, submitter) {
    if (!form || form.dataset.submitting === '1') {
      return;
    }
    form.dataset.submitting = '1';
    var button = submitter || form.querySelector('button[type="submit"]');
    if (button) {
      button.setAttribute('aria-busy', 'true');
      button.disabled = true;
      var label = button.getAttribute('data-busy-label') || 'Saving…';
      button.textContent = label;
    }
  }

  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!form || form.tagName !== 'FORM') {
      return;
    }
    if (form.dataset.submitting === '1') {
      event.preventDefault();
      return;
    }
    lockForm(form, event.submitter);
  });

  document.addEventListener('DOMContentLoaded', function () {
    var flash = document.querySelector('.flash');
    if (flash) {
      window.setTimeout(function () {
        flash.classList.add('is-idle');
      }, 3800);
    }
  });
})();
