'use strict';

const verification = document.querySelector('[data-form-codigo]');
if (verification) {
  const value = verification.querySelector('[name="codigo"]');
  const group = verification.querySelector('[data-casillas-codigo]');
  const digits = Array.from(group.querySelectorAll('input'));
  const numeric = (text) => text.replace(/[^0-9]/g, '');

  function focusDigit(index) {
    digits[index].focus();
    digits[index].select();
  }

  function fillDigits(index, text) {
    const numbers = numeric(text);
    const start = numbers.length >= digits.length ? 0 : index;
    Array.from(numbers.slice(0, digits.length - start)).forEach((number, offset) => {
      digits[start + offset].value = number;
    });
    focusDigit(Math.min(start + numbers.length, digits.length - 1));
  }

  value.hidden = true;
  value.required = false;
  value.removeAttribute('autocomplete');
  verification.querySelector('#recuperacion-label').htmlFor = digits[0].id;
  group.hidden = false;

  digits.forEach((input, index) => {
    input.disabled = false;
    input.required = true;
    input.pattern = '[0-9]';
    input.addEventListener('focus', () => input.select());
    input.addEventListener('input', () => {
      const numbers = numeric(input.value);
      input.value = '';
      if (numbers) fillDigits(index, numbers);
    });
    input.addEventListener('paste', (event) => {
      event.preventDefault();
      fillDigits(index, event.clipboardData.getData('text'));
    });
    input.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowLeft' && index > 0) {
        event.preventDefault();
        focusDigit(index - 1);
      } else if (event.key === 'ArrowRight' && index + 1 < digits.length) {
        event.preventDefault();
        focusDigit(index + 1);
      } else if (event.key === 'Backspace' && !input.value && index > 0) {
        event.preventDefault();
        digits[index - 1].value = '';
        focusDigit(index - 1);
      }
    });
  });

  verification.addEventListener('submit', () => {
    value.value = digits.map((input) => input.value).join('');
  });
}

const resend = document.querySelector('[data-reenviar]');
if (resend) {
  const deadline = Date.now() + Number(resend.dataset.reenviar) * 1000;
  function updateResend() {
    const remaining = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    resend.disabled = remaining > 0;
    resend.textContent = remaining ? `Reenviar código en ${remaining} s` : 'Reenviar código';
    if (remaining) setTimeout(updateResend, 250);
  }
  updateResend();
}
