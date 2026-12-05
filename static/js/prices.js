/* Folioview — price table: client-side guard mirrors the server validation. */
(function () {
  'use strict';

  function positive(raw) {
    var value = parseFloat(raw);
    return isFinite(value) && value > 0;
  }

  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('form[id^="asset-form-"]').forEach(function (form) {
      form.addEventListener('submit', function (event) {
        var assetId = form.id.replace('asset-form-', '');
        var priceInput = document.getElementById('price-' + assetId);
        var fxInput = document.getElementById('fx-' + assetId);
        var message = null;

        if (priceInput && !positive(priceInput.value)) {
          priceInput.setAttribute('aria-invalid', 'true');
          message = 'Price must be a number greater than zero.';
        }
        if (!message && fxInput && !positive(fxInput.value)) {
          fxInput.setAttribute('aria-invalid', 'true');
          message = 'FX to USD must be a number greater than zero.';
        }
        if (message) {
          event.preventDefault();
          event.stopImmediatePropagation();
          var cell = form.parentElement;
          var slot = cell ? cell.querySelector('.js-row-error') : null;
          if (!slot && cell) {
            slot = document.createElement('span');
            slot.className = 'field__error js-row-error';
            cell.appendChild(slot);
          }
          if (slot) {
            slot.textContent = message;
          }
        }
      }, true);
    });
  });
})();
