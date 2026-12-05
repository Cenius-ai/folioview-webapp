/* Folioview — login / register affordances. */
(function () {
  'use strict';

  var DEMO_EMAIL = 'cenius@cenius.ai';
  var DEMO_PASSWORD = 'cenius';

  function togglePassword() {
    var button = document.getElementById('password-toggle');
    var input = document.getElementById('password');
    if (!button || !input) {
      return;
    }
    button.addEventListener('click', function () {
      var showing = input.getAttribute('type') === 'text';
      input.setAttribute('type', showing ? 'password' : 'text');
      button.textContent = showing ? 'Show' : 'Hide';
      button.setAttribute('aria-pressed', showing ? 'false' : 'true');
      input.focus();
    });
  }

  function fillDemo() {
    var button = document.getElementById('use-demo');
    var email = document.getElementById('email');
    var password = document.getElementById('password');
    if (!button || !email || !password) {
      return;
    }
    button.addEventListener('click', function () {
      email.value = DEMO_EMAIL;
      password.value = DEMO_PASSWORD;
      email.classList.add('input--filled');
      var submit = document.getElementById('login-submit');
      if (submit) {
        submit.focus();
      }
    });
  }

  function focusFirstInvalid() {
    var invalid = document.querySelector('.field--invalid input, .field--invalid select');
    if (invalid) {
      invalid.focus();
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    togglePassword();
    fillDemo();
    focusFirstInvalid();
  });
})();
