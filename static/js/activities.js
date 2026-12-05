/* Folioview — activity form: live cash-impact preview + first-error focus. */
(function () {
  'use strict';

  function money(value, currency) {
    var symbols = { USD: '$', EUR: '€', GBP: '£' };
    var prefix = symbols[currency] || '';
    var sign = value < 0 ? '-' : '';
    return sign + prefix + Math.abs(value).toLocaleString('en-US', {
      minimumFractionDigits: 2, maximumFractionDigits: 2
    });
  }

  function init() {
    var form = document.getElementById('activity-form');
    if (!form) {
      return;
    }
    var preview = document.getElementById('activity-preview');
    var typeInput = form.querySelector('#type');
    var quantityInput = form.querySelector('#quantity');
    var priceInput = form.querySelector('#unit_price');
    var feeInput = form.querySelector('#fee');
    var assetInput = form.querySelector('#asset_id');

    function currencyOfSelectedAsset() {
      if (!assetInput || !assetInput.selectedOptions || !assetInput.selectedOptions.length) {
        return 'USD';
      }
      var match = /\(([A-Z]{3})\)/.exec(assetInput.selectedOptions[0].textContent || '');
      return match ? match[1] : 'USD';
    }

    function update() {
      if (!preview) {
        return;
      }
      var quantity = parseFloat(quantityInput && quantityInput.value);
      var price = parseFloat(priceInput && priceInput.value);
      var fee = parseFloat(feeInput && feeInput.value);
      if (!isFinite(fee)) {
        fee = 0;
      }
      if (!isFinite(quantity) || !isFinite(price) || quantity <= 0 || price <= 0) {
        preview.textContent = 'Cash impact appears here once quantity and price are filled in.';
        return;
      }
      var gross = quantity * price;
      var type = typeInput ? typeInput.value : 'BUY';
      var impact = type === 'BUY' ? -(gross + fee) : gross - fee;
      var label = type === 'BUY' ? 'Cash out' : (type === 'SELL' ? 'Cash in' : 'Dividend received');
      preview.textContent = label + ': ' + money(impact, currencyOfSelectedAsset()) + ' (fee ' + money(fee, currencyOfSelectedAsset()) + ' included)';
    }

    [typeInput, quantityInput, priceInput, feeInput, assetInput].forEach(function (input) {
      if (input) {
        input.addEventListener('input', update);
        input.addEventListener('change', update);
      }
    });
    update();

    var invalid = form.querySelector('[aria-invalid="true"]');
    if (invalid) {
      invalid.focus();
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
