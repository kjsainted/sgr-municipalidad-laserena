/* Listas dependientes de los formularios (RF-003 y requisitos de la segunda entrega):
   cada lista muestra solo las opciones de la delegación y del cargo que corresponden. */
(() => {
  'use strict';
  // Contador bajo cada texto largo: muestra cuánto queda antes del límite que también valida el servidor.
  document.querySelectorAll('form textarea[maxlength]').forEach(area => {
    const limite = Number(area.getAttribute('maxlength'));
    if (!limite || area.dataset.contadorListo) return;
    area.dataset.contadorListo = '1';
    const contador = document.createElement('div');
    contador.className = 'contador-caracteres';
    contador.id = `${area.id || area.name}-contador`;
    area.setAttribute('aria-describedby', `${area.getAttribute('aria-describedby') || ''} ${contador.id}`.trim());
    area.insertAdjacentElement('afterend', contador);
    const actualizar = () => {
      const usados = area.value.length;
      contador.textContent = `${usados.toLocaleString('es-CL')} de ${limite.toLocaleString('es-CL')} caracteres`;
      const cerca = usados >= limite * 0.9;
      contador.classList.toggle('cerca-del-limite', cerca);
      // Solo se anuncia al acercarse al límite, para no leer cada tecla.
      if (cerca) contador.setAttribute('aria-live', 'polite'); else contador.removeAttribute('aria-live');
    };
    area.addEventListener('input', actualizar);
    actualizar();
  });

  const form = document.querySelector('#record-form');
  if (!form) return;

  // SIN-ID-3-63: un segundo clic o Enter no vuelve a enviar el registro mientras se guarda.
  form.addEventListener('submit', evento => {
    if (form.dataset.enviando) { evento.preventDefault(); return; }
    form.dataset.enviando = '1';
    form.querySelectorAll('button[type="submit"]').forEach(boton => {
      boton.disabled = true;
      boton.setAttribute('aria-busy', 'true');
      boton.dataset.textoOriginal = boton.textContent;
      boton.textContent = 'Guardando…';
    });
  });
  // Si el navegador restaura la página desde su caché (botón Atrás), el formulario vuelve a quedar disponible.
  window.addEventListener('pageshow', () => {
    delete form.dataset.enviando;
    form.querySelectorAll('button[type="submit"][aria-busy]').forEach(boton => {
      boton.disabled = false;
      boton.removeAttribute('aria-busy');
      if (boton.dataset.textoOriginal) boton.textContent = boton.dataset.textoOriginal;
    });
  });

  // Campos que solo aplican si se marca una casilla (p. ej. la fecha de compromiso al ingresar al tubo).
  form.querySelectorAll('[data-depende-de]').forEach(campo => {
    const casilla = form.querySelector(`[name="${campo.dataset.dependeDe}"]`);
    const contenedor = campo.closest('.form-field');
    if (!casilla || !contenedor) return;
    const actualizar = () => { contenedor.hidden = !casilla.checked; campo.required = casilla.checked; };
    casilla.addEventListener('change', actualizar);
    actualizar();
  });

  const normalizar = text => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

  // Cuenta global sin delegación elegida: las listas que dependen de ella quedan vacías hasta elegirla.
  // Se indica en la propia lista para que no parezca un error.
  const delegacionPendiente = form.querySelector('[data-recargar-delegacion]');
  if (delegacionPendiente && !delegacionPendiente.value) {
    form.querySelectorAll('select:not([data-recargar-delegacion])').forEach(select => {
      const opciones = [...select.options].filter(option => option.value);
      if (opciones.length || select.multiple) return;
      const aviso = select.options[0] || new Option('', '');
      aviso.textContent = 'Primero elige la delegación';
      if (!select.options.length) select.add(aviso);
      select.disabled = true;
      select.dataset.esperaDelegacion = '';
    });
  }

  // Cuenta global: al elegir la delegación se recarga el formulario con sus opciones.
  form.querySelectorAll('[data-recargar-delegacion]').forEach(select => {
    select.addEventListener('change', () => {
      if (!/^\d{1,12}$/.test(select.value)) return;
      const url = new URL(window.location.href);
      url.searchParams.set('delegacion', select.value);
      window.location.assign(url);
    });
  });

  // Buscador para listas largas: filtra sin perder la opción seleccionada.
  function hacerBuscable(select) {
    if (select.dataset.buscadorListo || select.disabled) return;
    const opciones = Array.from(select.options);
    if (opciones.length <= 15) return;
    select.dataset.buscadorListo = 'true';
    const input = document.createElement('input');
    input.type = 'search';
    input.className = 'form-control select-buscador';
    input.placeholder = 'Escribe para buscar…';
    input.setAttribute('aria-label', `Buscar en ${select.labels?.[0]?.textContent.trim() || 'la lista'}`);
    input.setAttribute('aria-controls', select.id);
    const estado = document.createElement('small');
    estado.className = 'select-buscador-estado';
    estado.setAttribute('aria-live', 'polite');
    select.before(input);
    select.after(estado);
    const total = opciones.filter(option => option.value).length;
    estado.textContent = `${total} opciones`;
    input.addEventListener('input', () => {
      const termino = normalizar(input.value.trim());
      const seleccion = select.value;
      const visibles = opciones.filter(option => !option.value || option.value === seleccion
        || !termino || normalizar(option.textContent).includes(termino));
      select.replaceChildren(...visibles);
      select.value = seleccion;
      const coincidencias = visibles.filter(option => option.value && normalizar(option.textContent).includes(termino)).length;
      estado.textContent = termino ? `${coincidencias} de ${total} opciones` : `${total} opciones`;
    });
  }
  form.querySelectorAll('select[data-buscable]').forEach(hacerBuscable);

  // Listas largas que buscan en el servidor (SelectRemoto): mínimo 2 caracteres y hasta 20 resultados.
  function hacerRemoto(select) {
    if (select.dataset.remotoListo || select.disabled) return;
    select.dataset.remotoListo = '1';
    const vacio = select.dataset.vacio || 'Sin vincular';
    const input = document.createElement('input');
    input.type = 'search';
    input.id = `${select.id}_buscar`;
    input.className = 'form-control autocompletar-input';
    input.autocomplete = 'off';
    input.placeholder = 'Escribe al menos 2 caracteres para buscar…';
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-expanded', 'false');
    const lista = document.createElement('ul');
    lista.id = `${select.id}_opciones`;
    lista.className = 'autocompletar-lista';
    lista.setAttribute('role', 'listbox');
    lista.hidden = true;
    input.setAttribute('aria-controls', lista.id);
    const estado = document.createElement('small');
    estado.id = `${select.id}_estado`;
    estado.className = 'autocompletar-estado';
    estado.setAttribute('aria-live', 'polite');
    input.setAttribute('aria-describedby', `${select.getAttribute('aria-describedby') || ''} ${estado.id}`.trim());
    const elegido = document.createElement('div');
    elegido.className = 'autocompletar-elegido';
    const elegidoTexto = document.createElement('span');
    const quitar = document.createElement('button');
    quitar.type = 'button';
    quitar.textContent = 'Quitar';
    elegido.append(elegidoTexto, quitar);
    const etiqueta = select.labels?.[0];
    if (etiqueta) etiqueta.htmlFor = input.id;
    quitar.setAttribute('aria-label', `Quitar ${etiqueta?.textContent.replace(':', '').trim() || 'selección'}`);
    select.hidden = true;
    select.tabIndex = -1;
    select.before(elegido, input, lista, estado);

    let activo = -1;
    let resultados = [];
    let espera;
    let controller;
    const cerrar = () => { lista.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); activo = -1; };
    function mostrarElegido() {
      const opcion = select.selectedOptions[0];
      const tiene = Boolean(opcion && opcion.value);
      elegido.hidden = !tiene;
      input.hidden = tiene;
      elegidoTexto.textContent = tiene ? opcion.textContent : '';
      estado.textContent = '';
    }
    function elegir(item) {
      select.replaceChildren(new Option(vacio, ''), new Option(item.texto, String(item.id), true, true));
      select.dispatchEvent(new Event('change', { bubbles: true }));
      input.value = '';
      cerrar();
      lista.replaceChildren();
      resultados = [];
      mostrarElegido();
      quitar.focus();
    }
    quitar.addEventListener('click', () => {
      select.replaceChildren(new Option(vacio, '', true, true));
      select.dispatchEvent(new Event('change', { bubbles: true }));
      mostrarElegido();
      input.focus();
    });
    function marcar(indice) {
      const filas = [...lista.children];
      if (!filas.length) return;
      activo = (indice + filas.length) % filas.length;
      filas.forEach((fila, i) => fila.setAttribute('aria-selected', String(i === activo)));
      input.setAttribute('aria-activedescendant', filas[activo].id);
      filas[activo].scrollIntoView({ block: 'nearest' });
    }
    function pintar(data) {
      resultados = Array.isArray(data.resultados) ? data.resultados : [];
      lista.replaceChildren(...resultados.map((item, i) => {
        const fila = document.createElement('li');
        fila.id = `${lista.id}-${i}`;
        fila.setAttribute('role', 'option');
        fila.setAttribute('aria-selected', 'false');
        fila.textContent = item.texto;
        fila.addEventListener('mousedown', evento => { evento.preventDefault(); elegir(item); });
        return fila;
      }));
      lista.hidden = !resultados.length;
      input.setAttribute('aria-expanded', String(Boolean(resultados.length)));
      activo = -1;
      estado.textContent = data.mensaje || `${resultados.length} resultado${resultados.length === 1 ? '' : 's'}${data.mas ? '; escribe más para acotar' : ''}.`;
    }
    async function buscar() {
      const termino = input.value.trim();
      if (termino.length < 2) { cerrar(); lista.replaceChildren(); estado.textContent = termino ? 'Escribe al menos 2 caracteres para buscar.' : ''; return; }
      controller?.abort();
      const actual = new AbortController();
      controller = actual;
      const url = new URL(select.dataset.autocompletarUrl, window.location.origin);
      url.searchParams.set('q', termino);
      const delegacion = form.dataset.delegacion || form.querySelector('[name="delegacion"]')?.value;
      if (delegacion) url.searchParams.set('delegacion', delegacion);
      estado.textContent = 'Buscando…';
      try {
        const response = await fetch(url, { signal: actual.signal, credentials: 'same-origin', headers: { Accept: 'application/json' } });
        if (!response.ok || response.redirected) throw new Error('autocompletar');
        const data = await response.json();
        if (controller === actual) pintar(data);
      } catch (error) {
        if (error.name !== 'AbortError') { cerrar(); estado.textContent = 'No se pudo buscar. Revisa tu conexión e inténtalo de nuevo.'; }
      }
    }
    input.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(buscar, 250); });
    input.addEventListener('keydown', evento => {
      if (evento.key === 'ArrowDown' && resultados.length) { evento.preventDefault(); lista.hidden = false; input.setAttribute('aria-expanded', 'true'); marcar(activo + 1); }
      else if (evento.key === 'ArrowUp' && resultados.length) { evento.preventDefault(); marcar(activo - 1); }
      else if (evento.key === 'Enter' && !lista.hidden && activo >= 0) { evento.preventDefault(); elegir(resultados[activo]); }
      else if (evento.key === 'Escape') { cerrar(); }
    });
    input.addEventListener('blur', () => setTimeout(cerrar, 120));
    mostrarElegido();
  }
  form.querySelectorAll('select[data-autocompletar-url]').forEach(hacerRemoto);

  // RF-003: al cambiar funcionario o cargo se cargan únicamente los ítems de ese cargo.
  const itemsUrl = form.dataset.itemsUrl;
  const item = form.querySelector('[name="item"]');
  const cargo = form.querySelector('[data-actividad-cargo]');
  const responsable = form.querySelector('[data-actividad-responsable]');
  if (!itemsUrl || !item || !cargo) return;
  // Campos de un solo cargo: tipo de gestión DISERCO (servicios) y caso social (gestor social).
  const soloCargo = [...form.querySelectorAll('[data-solo-cargo]')];
  function mostrarSegunCargo() {
    soloCargo.forEach(campo => {
      const visible = cargo.value === campo.dataset.soloCargo;
      const contenedor = campo.closest('.form-field') || campo.parentElement;
      contenedor.hidden = !visible;
      if (!visible) campo.value = '';
    });
  }
  mostrarSegunCargo();
  let controller;
  async function recargarItems() {
    controller?.abort();
    const actual = new AbortController();
    controller = actual;
    const url = new URL(itemsUrl, window.location.origin);
    const delegacion = new URL(window.location.href).searchParams.get('delegacion');
    if (delegacion) url.searchParams.set('delegacion', delegacion);
    if (responsable?.value) url.searchParams.set('responsable', responsable.value);
    if (cargo.value) url.searchParams.set('cargo', cargo.value);
    try {
      const response = await fetch(url, { signal: actual.signal, credentials: 'same-origin', headers: { Accept: 'application/json' } });
      if (!response.ok || response.redirected) throw new Error('items');
      const data = await response.json();
      if (controller !== actual || !Array.isArray(data.items)) return;
      const previo = item.value;
      item.replaceChildren(new Option('---------', ''), ...data.items.map(it => new Option(it.nombre, String(it.id))));
      item.value = data.items.some(it => String(it.id) === previo) ? previo : '';
      delete item.dataset.buscadorListo;
      item.previousElementSibling?.classList.contains('select-buscador') && item.previousElementSibling.remove();
      item.nextElementSibling?.classList.contains('select-buscador-estado') && item.nextElementSibling.remove();
      hacerBuscable(item);
      cargo.value = data.cargo || '';
      cargo.disabled = Boolean(data.cargo_fijo);
      mostrarSegunCargo();
    } catch (error) {
      if (error.name !== 'AbortError') item.setCustomValidity('');
    }
  }
  responsable?.addEventListener('change', recargarItems);
  cargo.addEventListener('change', recargarItems);
})();
