(() => {
  'use strict';
  const form = document.querySelector('#evidence-upload');
  if (!form) return;

  const input = form.elements.archivo;
  const button = form.querySelector('[type="submit"]');
  const error = document.querySelector('#evidence-photo-error');
  const maxBytes = 2 * 1024 * 1024;
  const maxSide = 1600;
  let preparedFile = null;

  async function preparePhoto(file) {
    const url = URL.createObjectURL(file);
    try {
      const image = new Image();
      image.src = url;
      try {
        await image.decode();
      } catch (decodeError) {
        if (file.size <= maxBytes) return file;
        throw decodeError;
      }

      const longestSide = Math.max(image.naturalWidth, image.naturalHeight);
      if (file.size <= maxBytes && longestSide <= maxSide) return file;

      const scale = Math.min(1, maxSide / longestSide);
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      const context = canvas.getContext('2d');
      context.fillStyle = '#fff';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);

      for (const quality of [0.86, 0.75, 0.6, 0.45]) {
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', quality));
        if (blob?.type === 'image/jpeg' && blob.size <= maxBytes) {
          return new File([blob], 'evidencia.jpg', {type: 'image/jpeg'});
        }
      }
      throw new Error('No se pudo reducir la foto.');
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  input.addEventListener('change', () => { error.hidden = true; });
  form.addEventListener('submit', async event => {
    const file = input.files[0];
    if (!file || file === preparedFile) return;

    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    error.hidden = true;
    try {
      const photo = await preparePhoto(file);
      if (input.files[0] !== file) return;
      if (photo !== file) {
        const transfer = new DataTransfer();
        transfer.items.add(photo);
        input.files = transfer.files;
      }
      preparedFile = input.files[0];
    } catch {
      if (input.files[0] === file) {
        error.hidden = false;
        error.focus();
      }
      return;
    } finally {
      button.disabled = false;
    }
    form.requestSubmit();
  });
})();
