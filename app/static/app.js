import * as L from './lectura.js';
const $ = i => document.getElementById(i), M = $('main');
const LANG = { en: 'Inglés', es: 'Español' };
const S = { lista: [], d: null, tit: null, idioma: 'todas', dim: 0, listo: false };

// Todo el contenido externo entra como texto, nunca como HTML.
function e(t, p, ...h) { const n = document.createElement(t); for (const [k, v] of Object.entries(p ?? {})) { if (v == null || v === false) continue; if (k === 'on') for (const [ev, f] of Object.entries(v)) n.addEventListener(ev, f); else if (k in n && k !== 'list') n[k] = v; else n.setAttribute(k, v === true ? '' : v); } n.append(...h.flat(9).filter(x => x != null && x !== false)); return n; }
const c = (t, k, ...h) => e(t, { className: k }, ...h);
const NS = 'http://www.w3.org/2000/svg';
const ico = d => { const s = document.createElementNS(NS, 'svg'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ico'); s.setAttribute('aria-hidden', 'true'); const p = document.createElementNS(NS, 'path'); p.setAttribute('d', d); s.append(p); return s; };
async function api(u, o) { let r; try { r = await fetch(u, o); } catch { throw Error('No hay conexión con el servidor. Intenta de nuevo.'); } const d = await r.json().catch(() => ({})); if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'Revisa los datos.'); return d; }
const fuera = (n, k, ...h) => e('a', { className: k ?? '', href: /^https?:\/\//.test(n.url) ? n.url : null, target: '_blank', rel: 'noopener noreferrer' }, h.length ? h : n.titulo);
const cuando = f => { const d = new Date(f); return isNaN(d) ? '' : d.toLocaleString('es', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }); };
const lista = x => x.length ? x.join(', ') : 'Ninguno';
// El análisis cita las notas por id (es131): se muestran como «ES 3» y abren la nota.
const clave = n => `${n.idioma.toUpperCase()} ${S.d.notas.filter(x => x.idioma === n.idioma).indexOf(n) + 1}`;
const T = t => t.split(/\b((?:en|es)\d+)\b/i).map((x, i) => { const n = i % 2 && S.d.notas.find(y => y.id === x.toLowerCase()); return n ? e('button', { type: 'button', className: 'ref t-' + n.idioma, title: n.titulo, 'aria-label': `Nota ${clave(n)}: ${n.titulo}`, on: { click: () => abrir(n) } }, clave(n)) : x; });
const titulo = t => { document.title = t + ': Dos narrativas'; };
const pon = (...h) => M.replaceChildren(c('div', 'vista', ...h));

const VISTAS = {
  hoy: ['Hoy', 'M3 11l9-8 9 8M5 10v10h14V10', hoy], comparar: ['Comparar', 'M4 5h6v14H4zM14 5h6v14h-6z', comparar],
  notas: ['Notas', 'M5 4h14v16H5zM8 9h8M8 13h8M8 17h5', notas], lectura: ['Tu lectura', 'M12 6c-2-2-5-2-9-2v14c4 0 7 0 9 2 2-2 5-2 9-2V4c-4 0-7 0-9 2zM12 6v14', lectura],
  analizar: ['Analizar', 'M11 4a7 7 0 100 14 7 7 0 000-14zM16 16l5 5', analizar],
};
for (const id of ['menu', 'abajo']) $(id).append(...Object.entries(VISTAS).map(([k, [n, d]]) => e('a', { href: '#' + k, 'data-v': k, title: n, 'aria-label': n }, ico(d), e('span', null, n))));

const vacio = que => pon(c('div', 'pila', e('h1', null, 'Todavía no hay un análisis'), c('p', 'lede', que), e('p', null, e('a', { className: 'btn p', href: '#analizar' }, 'Hacer el primero'))));

function titularesDe(i) {
  const caja = c('div', 'pila'); let n = 6;
  const pinta = () => { const t = (S.tit ?? []).filter(x => x.idioma === i);
    caja.replaceChildren(S.tit === null ? c('p', 'm', 'Leyendo los sitios…') : !t.length ? c('p', 'm', 'Los medios no respondieron. Intenta en un minuto.') : c('ul', 'lista', t.slice(0, n).map(x => e('li', null, fuera(x, 'tit', e('span', { lang: i }, x.titulo), c('span', 'm s', `${x.medio}, ${cuando(x.fecha)}`))))),
      t.length > n ? e('div', null, e('button', { className: 'btn', type: 'button', on: { click: () => { n += 6; pinta(); } } }, 'Ver 6 más')) : ''); };
  pinta(); if (S.tit === null) esperaTit.then(pinta); return caja;
}
function hoy() {
  titulo('Hoy'); const d = S.d, C = d?.comparacion;
  pon(d ? c('div', 'pila', c('p', 'm', `${d.tema}, ${d.hechos ? d.hechos.length + ' hechos en ambos idiomas, ' : ''}${d.notas.length} notas de ${d.recolectadas} leídas`), e('h1', { className: C.titular.length > 110 ? 'largo' : '' }, C.titular),
      c('div', 'fila', e('a', { className: 'btn p', href: '#lectura' }, 'Leer a fondo'), e('a', { className: 'btn', href: '#comparar' }, 'Ver la comparación')))
    : c('div', 'pila', e('h1', null, 'El mismo hecho, contado dos veces'), c('p', 'lede', 'Compara cómo narran un tema los medios en inglés y en español. Elige un tema y Claude lee las notas de los dos lados.'), e('p', null, e('a', { className: 'btn p', href: '#analizar' }, 'Hacer el primer análisis'))),
    d && c('div', 'dos', c('section', 'col en', e('h2', null, 'En inglés'), c('p', 'texto', T(C.narrativa_ingles))), c('section', 'col es', e('h2', null, 'En español'), c('p', 'texto', T(C.narrativa_espanol)))),
    c('section', 'pila', e('h2', null, 'Titulares de ahora'), c('div', 'dos', ['en', 'es'].map(i => c('div', 'col ' + i, e('h3', null, LANG[i]), titularesDe(i))))),
    c('p', 'fila s movil', e('a', { href: '/feed.xml' }, 'RSS'), e('a', { href: '/privacidad' }, 'Privacidad')));
}
function barras(nombre, campo) {
  const N = S.d.notas, vs = [...new Set(N.map(n => n.ficha[campo]))], q = (i, v) => N.filter(n => n.idioma === i && n.ficha[campo] === v).length, max = Math.max(...vs.flatMap(v => [q('en', v), q('es', v)]));
  vs.sort((a, b) => q('en', b) + q('es', b) - q('en', a) - q('es', a));
  const b = x => { const i = e('i'); requestAnimationFrame(() => requestAnimationFrame(() => { i.style.width = x / max * 85 + '%'; })); return i; };
  return c('section', 'pila', e('h2', null, nombre), c('div', 'barras', e('div', { className: 'barra' }, e('div', null, e('b', { className: 't-en' }, 'Inglés')), e('span'), e('div', null, e('b', { className: 't-es' }, 'Español'))),
    vs.map(v => c('div', 'barra', e('div', null, q('en', v), b(q('en', v))), e('span', null, v), e('div', null, b(q('es', v)), q('es', v))))), c('p', 'm s', `Número de notas, de ${N.filter(n => n.idioma === 'en').length} en inglés y ${N.filter(n => n.idioma === 'es').length} en español.`));
}
function comparar() {
  titulo('Comparar'); const d = S.d; if (!d) return vacio('La comparación aparece cuando Claude termina de leer las notas de un tema.');
  const C = d.comparacion, por = Object.fromEntries(d.notas.map(n => [n.id, n])), hoja = c('div', 'pila'), nav = e('nav', { 'aria-label': 'Dimensiones' });
  const ver = i => { S.dim = i; const x = C.dimensiones[i]; [...nav.children].forEach((b, k) => b.setAttribute('aria-pressed', k === i));
    hoja.replaceChildren(e('h3', null, x.dimension), c('div', 'dos', c('div', 'col en', e('b', { className: 't-en' }, 'Inglés'), c('p', 'texto', T(x.ingles))), c('div', 'col es', e('b', { className: 't-es' }, 'Español'), c('p', 'texto', T(x.espanol)))), e('p', null, T(x.lectura)),
      x.notas.length ? c('div', 'pila', c('p', 'm s', 'Notas que lo sustentan'), c('ul', 'lista', x.notas.map(k => e('li', null, e('button', { className: 'tit', type: 'button', on: { click: () => abrir(por[k]) } }, e('span', { lang: por[k].idioma }, por[k].titulo), c('span', 'm s', `${clave(por[k])}, ${por[k].medio}`)))))) : ''); };
  nav.append(...C.dimensiones.map((x, i) => e('button', { type: 'button', on: { click: () => ver(i) } }, x.dimension)));
  if (C.dimensiones.length) ver(Math.min(S.dim, C.dimensiones.length - 1));
  pon(c('div', 'pila', e('h1', null, 'Comparar'), c('p', 'lede', C.titular)), barras('Encuadre de las notas', 'encuadre'), barras('Tono', 'tono'),
    d.hechos?.length && c('section', 'pila', e('h2', null, 'Hecho por hecho'), c('p', 'm', 'Cada hecho se publicó en los dos idiomas.'), c('div', 'hechos', d.hechos.map((h, i) => e('details', { open: i === 0 }, e('summary', null, h.hecho, c('span', 'm s', h.relacion)), c('div', 'pila', c('p', 'fuerte', T(h.diferencia)),
      c('div', 'dos', [['en', h.en_ingles, h.solo_ingles], ['es', h.en_espanol, h.solo_espanol]].map(([l, t, solo]) => c('div', 'col ' + l, e('b', { className: 't-' + l }, LANG[l]), c('p', 'texto', T(t)), solo.length > 0 && [c('p', 'm s', 'Solo de este lado'), e('ul', null, solo.map(x => e('li', null, T(x))))], h.notas.map(k => por[k]).filter(n => n?.idioma === l).map(n => e('button', { className: 'tit', type: 'button', on: { click: () => abrir(n) } }, e('span', { lang: l }, n.titulo), c('span', 'm s', `${clave(n)}, ${n.medio}`))))))))))),
    c('section', 'pila', e('h2', null, 'Dimensión por dimensión'), c('div', 'dims', nav, hoja)),
    C.vocabulario.length && c('section', 'pila', e('h2', null, 'Mismo concepto, otras palabras'), c('ul', 'lista', C.vocabulario.map(v => e('li', null, c('div', 'tit', e('span', null, `${v.concepto}: `, e('b', { className: 't-en', lang: 'en' }, T(v.en_ingles)), ' / ', e('b', { className: 't-es' }, T(v.en_espanol))), c('span', 'm s', T(v.matiz))))))),
    c('div', 'dos', c('section', 'pila', e('h2', null, 'En qué coinciden'), e('ul', null, C.coincidencias.map(x => e('li', null, T(x))))), c('section', 'pila', e('h2', null, 'Límites de este análisis'), e('ul', null, C.limitaciones.map(x => e('li', null, T(x)))))),
    c('div', 'fila', e('a', { className: 'btn', href: `/api/analisis/${d.id}/csv` }, 'Descargar CSV'), e('a', { className: 'btn', href: `/api/analisis/${d.id}`, download: `${d.id}.json` }, 'Descargar JSON')));
}
function ficha(n) { const f = n.ficha; return [e('h2', { lang: n.idioma }, n.titulo), c('p', 'm', `${n.medio}, ${LANG[n.idioma].toLowerCase()}`), c('p', 'texto', f.resumen),
  e('dl', null, [['Encuadre', `${f.encuadre}. ${f.explicacion_encuadre}`], ['Tono', f.tono], ['Quién actúa', lista(f.protagonistas)], ['A quién afecta', lista(f.afectados)], ['A quién se atribuye el problema', lista(f.responsables)], ['Voces citadas', lista(f.voces_citadas)], ['Palabras con carga', lista(f.palabras_clave)], ['Lo que falta', lista(f.omisiones)]].map(([a, b]) => e('div', null, e('dt', null, a), e('dd', null, b)))),
  f.citas.map(q => e('blockquote', { lang: n.idioma }, `“${q.texto}”`, e('div', { className: 'm s', lang: 'es' }, q.por_que_importa))), e('p', null, fuera(n, 'btn p', `Leer en ${n.medio}`))]; }
function abrir(n) { $('dcue').replaceChildren(...ficha(n).flat()); $('panel').showModal(); $('panel').scrollTop = 0; }
function notas() {
  titulo('Notas'); if (!S.d) return vacio('Aquí verás cada nota con su encuadre, sus voces y lo que deja fuera.');
  const caja = c('ul', 'lista'), seg = e('div', { className: 'seg', role: 'group', 'aria-label': 'Idioma' });
  const ver = i => { S.idioma = i; [...seg.children].forEach(b => b.setAttribute('aria-pressed', b.dataset.i === i));
    caja.replaceChildren(...S.d.notas.filter(n => i === 'todas' || n.idioma === i).map(n => e('li', null, e('button', { className: 'tit', type: 'button', on: { click: () => abrir(n) } }, e('span', { lang: n.idioma }, n.titulo), c('span', 'm s', e('b', { className: 't-' + n.idioma }, clave(n)), ` ${n.medio}. Encuadre: ${n.ficha.encuadre}. Tono: ${n.ficha.tono}.`))))); };
  seg.append(...[['todas', 'Todas'], ['en', 'Inglés'], ['es', 'Español']].map(([i, t]) => e('button', { type: 'button', 'data-i': i, on: { click: () => ver(i) } }, t)));
  ver(S.idioma); pon(c('div', 'pila', e('h1', null, 'Notas'), e('div', null, seg)), caja);
}
const opciones = (nombre, leyenda, ops, valor) => e('fieldset', null, e('legend', null, leyenda), c('div', 'ops', ops.map(o => e('label', null, e('input', { type: 'radio', name: nombre, value: o, required: true, checked: String(valor) === String(o) }), e('span', null, o)))));
function elegir(nv, hechas) {
  // Primero lo que no se ha leído; las notas se reparten entre los dos idiomas.
  const v = hechas.flatMap(h => h.notas), orden = i => S.d.notas.filter(n => n.idioma === i).sort((a, b) => v.filter(x => x === S.d.id + a.id).length - v.filter(x => x === S.d.id + b.id).length);
  if (nv.notas === 1) return [orden(hechas.length % 2 ? 'es' : 'en')[0].id];
  if (S.d.hechos?.length >= nv.notas / 2) { // cada pareja cuenta el mismo hecho
    const leidas = h => h.notas.filter(i => v.includes(S.d.id + i)).length, nota = i => S.d.notas.find(n => n.id === i);
    return [...S.d.hechos].sort((a, b) => leidas(a) - leidas(b)).slice(0, nv.notas / 2).flatMap(h => ['en', 'es'].map(l => h.notas.find(i => nota(i).idioma === l)));
  }
  return [...orden('en').slice(0, nv.notas / 2), ...orden('es').slice(0, nv.notas / 2)].map(n => n.id);
}
function lectura() {
  titulo('Tu lectura'); const g = L.cargar(), H = g.hechas;
  if (g.borrador && S.d?.id === g.borrador.analisis) return ejercicio(g);
  const sug = L.sugerido(H), p = L.puntos(H), ult = H.at(-1);
  pon(c('div', 'pila', e('h1', null, H.length ? 'Tu lectura' : 'Leer a fondo cuesta. Aquí vale más.'), c('p', 'lede', 'Los puntos llegan al terminar, y crecen con la profundidad. Hojear no suma, pausar no resta y no hay rachas que perder.')),
    S.d ? c('section', 'pila', e('h2', null, 'Elige cuánto quieres profundizar'), c('div', 'niveles', L.NIVELES.map(n => e('button', { type: 'button', className: 'carta nivel' + (n.id === sug ? ' sug' : ''), on: { click: () => { g.borrador = { analisis: S.d.id, nivel: n.id, notas: elegir(n, H), texto: '', encuadre: '' }; L.guardar(g); lectura(); M.scrollTop = 0; } } },
      e('h3', null, n.nombre), e('span', null, n.pide), c('span', 'm s', `Unos ${n.min} minutos, ${n.puntos} ${n.puntos === 1 ? 'punto' : 'puntos'}`), n.id === sug && e('b', { className: 's' }, 'Sugerido para ti')))))
      : c('div', 'carta pila', e('p', null, 'Los ejercicios se arman con las notas de un análisis. Todavía no hay ninguno.'), e('p', null, e('a', { className: 'btn p', href: '#analizar' }, 'Hacer el primero'))),
    H.length ? c('section', 'pila', e('h2', null, 'Tu avance'), c('div', 'dos', c('div', 'pila', c('span', 'grande', p), e('span', null, `puntos en ${H.length} ${H.length === 1 ? 'lectura terminada' : 'lecturas terminadas'}`)), c('div', 'pila', c('span', 'grande', L.peso(H).toFixed(1)), e('span', null, 'peso del esfuerzo. En 1 te cuesta lo previsto; si baja, profundizar se te está haciendo más ligero.'))),
      e('h3', null, 'Lo que has escrito'), c('ul', 'lista', H.slice(-10).reverse().map(h => e('li', null, c('div', 'tit', e('span', null, h.texto), c('span', 'm s', `${L.nivel(h.nivel).nombre}, ${h.tema}, ${cuando(h.fecha)}`))))),
      e('div', null, e('button', { className: 'btn', type: 'button', on: { click: () => { if (confirm('¿Borrar tu avance y lo que escribiste en este navegador?')) { L.borrar(); lectura(); } } } }, 'Borrar mi avance'))) : '',
    e('details', null, e('summary', null, 'De dónde sale este sistema'), c('div', 'pila s m', e('p', null, 'Se basa en el marco de recalibración del esfuerzo de Wiradhany, Parry y Aru (Nature Human Behaviour, 2026): lo que recompensa al instante y sin esfuerzo puede hacer que lo exigente parezca valer menos. Por eso aquí la recompensa llega al terminar.'), e('p', null, 'Es una teoría, todavía por comprobar. Los niveles y números son nuestros, no del estudio, y no miden tu capacidad. Todo se guarda solo en este navegador.'), e('p', null, e('a', { href: 'https://doi.org/10.1038/s41562-026-02500-w', target: '_blank', rel: 'noopener noreferrer' }, 'Ver el estudio')))));
}
const ENC = ['conflicto', 'interés humano', 'seguridad', 'legal o político', 'económico', 'comunidad y resistencia', 'derechos y justicia', 'servicio o información práctica', 'otro'];
function ejercicio(g) {
  const b = g.borrador, n = L.nivel(b.nivel), N = b.notas.map(i => S.d.notas.find(x => x.id === i)).filter(Boolean), falta = c('p', 'm s'), aviso = e('p', { className: 'err', role: 'alert' });
  const cuenta = t => { const f = n.largo - t.trim().length; falta.textContent = f > 0 ? `Faltan ${f} caracteres.` : 'Listo.'; };
  const ta = e('textarea', { value: b.texto, required: true, maxLength: 4000, on: { input: () => { b.texto = ta.value; cuenta(ta.value); L.guardar(g); } } }); cuenta(b.texto);
  const f = e('form', { className: 'pila', noValidate: true, on: { submit: v => { v.preventDefault(); const enc = new FormData(f).get('enc'); if (ta.value.trim().length < n.largo) { aviso.textContent = `Escribe al menos ${n.largo} caracteres. ${falta.textContent}`; ta.focus(); return; } if (n.id === 1 && !enc) { aviso.textContent = 'Elige un encuadre.'; return; } b.encuadre = enc ?? ''; revelar(g, N); M.scrollTop = 0; } } },
    n.id === 1 && opciones('enc', '¿Desde qué ángulo la cuenta?', ENC, b.encuadre), e('label', { className: 'campo' }, 'Con tus palabras', ta), falta, aviso, c('div', 'fila', e('button', { className: 'btn p' }, 'Terminar y comparar'), e('button', { className: 'btn', type: 'button', on: { click: () => { location.hash = '#hoy'; } } }, 'Seguir después')));
  pon(c('div', 'pila', e('h1', null, n.nombre), c('p', 'lede', n.pide)),
    c('section', 'pila', e('h2', null, N.length === 1 ? 'Lee esta nota' : 'Lee estas notas'), c('ul', 'lista', N.map(x => e('li', null, fuera(x, 'tit', e('span', { lang: x.idioma }, x.titulo), c('span', 'm s', e('b', { className: 't-' + x.idioma }, LANG[x.idioma]), ` ${x.medio}. Se abre en otra pestaña.`)))))), f,
    e('div', null, e('button', { className: 'btn', type: 'button', on: { click: () => { g.borrador = null; L.guardar(g); lectura(); } } }, 'Descartar y elegir otra')));
}
function revelar(g, N) {
  const b = g.borrador, n = L.nivel(b.nivel), C = S.d.comparacion, aviso = e('p', { className: 'err', role: 'alert' });
  const f = e('form', { className: 'carta pila', noValidate: true, on: { submit: v => { v.preventDefault(); const d = new FormData(f); if (!d.get('peso') || !d.get('valio')) { aviso.textContent = 'Responde las dos preguntas.'; return; }
      g.hechas.push({ nivel: n.id, peso: +d.get('peso'), valio: +d.get('valio'), texto: b.texto.trim(), tema: S.d.tema, notas: b.notas.map(i => S.d.id + i), fecha: new Date().toISOString() }); g.hechas = g.hechas.slice(-200); g.borrador = null;
      if (!L.guardar(g)) { aviso.textContent = 'Este navegador no permite guardar tu avance.'; return; } lectura(); M.scrollTop = 0; } } },
    e('h2', null, `Terminaste: ${n.puntos} ${n.puntos === 1 ? 'punto' : 'puntos'}`), opciones('peso', '¿Cuánto te pesó? 1 es ligero, 5 es muy pesado', [1, 2, 3, 4, 5]), opciones('valio', '¿Valió la pena? 1 es nada, 5 es mucho', [1, 2, 3, 4, 5]), aviso, e('div', null, e('button', { className: 'btn p' }, 'Guardar mi lectura')));
  pon(c('div', 'pila', e('h1', null, 'Tu lectura frente a la de Claude'), c('p', 'lede', 'Ninguna es la respuesta correcta. Mira dónde difieren y vuelve a la nota si dudas.')),
    c('div', 'dos', c('section', 'pila', e('h2', null, 'Tú'), b.encuadre && e('p', null, `Encuadre: ${b.encuadre}`), c('p', 'texto', b.texto)), c('section', 'pila', e('h2', null, 'Claude'), n.id === 1 ? [e('p', null, `Encuadre: ${N[0].ficha.encuadre}`), c('p', 'texto', N[0].ficha.explicacion_encuadre)] : n.id === 2 ? N.map(x => e('div', null, e('b', { className: 't-' + x.idioma }, x.medio), c('p', 'texto', x.ficha.explicacion_encuadre))) : [c('p', 'texto', C.titular), c('p', 'texto', T(C.narrativa_ingles)), c('p', 'texto', T(C.narrativa_espanol))])), f);
}
let siguiendo = false;
function analizar() {
  titulo('Analizar'); const msg = e('p', { role: 'status', id: 'msg' }), btn = e('button', { className: 'btn p', disabled: siguiendo }, 'Analizar'), src = c('p', 'm s');
  const tema = e('input', { required: true, minLength: 3, maxLength: 200, value: 'inmigración', autocomplete: 'off' }), clave = e('input', { type: 'password', required: true, autocomplete: 'current-password' });
  const f = e('form', { className: 'carta pila', on: { submit: async v => { v.preventDefault(); btn.disabled = true; msg.className = ''; msg.textContent = 'Empezando…'; try { await api('/api/analizar', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Clave': clave.value }, body: JSON.stringify({ tema: tema.value }) }); seguir(); } catch (x) { btn.disabled = false; msg.className = 'err'; msg.textContent = x.message; } } } },
    e('label', { className: 'campo' }, 'Tema', tema), e('label', { className: 'campo' }, 'Clave de acceso', clave), e('div', null, btn), msg);
  pon(c('div', 'pila', e('h1', null, 'Analizar un tema'), c('p', 'lede', 'Se leen las notas recientes de los seis medios. Solo entran hechos publicados en inglés y en español, con al menos 10 notas en total. Para buscar en todo, escribe «todas las noticias».')), !S.listo && c('p', 'err', 'Falta la llave de Anthropic en el servidor. Hasta entonces no se puede analizar.'), f, src);
  api('/api/fuentes').then(l => { src.textContent = ['en', 'es'].map(i => `${LANG[i]}: ${l.filter(x => x.idioma === i).map(x => x.medio).join(', ')}.`).join(' '); }).catch(() => {});
}
async function seguir() {
  if (siguiendo) return; siguiendo = true; let fallas = 0;
  const di = (t, err) => { const m = $('msg'); if (m) { m.textContent = t; m.className = err ? 'err' : ''; } };
  for (;;) { let s; try { s = await api('/api/estado'); fallas = 0; } catch (x) { if (++fallas > 8) { siguiendo = false; di(x.message, true); break; } }
    if (!s || s.activo) { if (s) di(s.paso + '…'); await new Promise(r => setTimeout(r, 2500)); continue; }
    siguiendo = false; if (s.ultimo) { await traer(s.ultimo); location.hash = '#hoy/' + s.ultimo; } else di(s.error || 'El servidor se reinició antes de terminar. Vuelve a intentarlo.', true); break; }
  const b = document.querySelector('form .btn.p'); if (b && $('msg')) b.disabled = false;
}
async function traer(id) {
  S.lista = await api('/api/analisis'); const cual = $('cual'); id = S.lista.some(x => x.id === id) ? id : S.lista[0]?.id;
  if (id) { S.d = await api('/api/analisis/' + id); S.dim = 0; } cual.hidden = !S.lista.length;
  cual.replaceChildren(...S.lista.map(x => e('option', { value: x.id, selected: x.id === id }, `${x.tema}, ${cuando(x.fecha)}${x.mismo_hecho ? '' : ' (método anterior)'}`)));
}
async function ruta(mueve) {
  const [v0, id] = location.hash.slice(1).split('/'), v = Object.hasOwn(VISTAS, v0) ? v0 : 'hoy';
  if (id && id !== S.d?.id) await traer(id);
  document.querySelectorAll('[data-v]').forEach(a => a.dataset.v === v ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  VISTAS[v][2](); M.scrollTop = 0; if (mueve) M.focus({ preventScroll: true });
}
const falla = x => pon(c('div', 'pila', e('h1', null, 'No se pudo cargar'), e('p', null, x.message), e('p', null, e('button', { className: 'btn p', type: 'button', on: { click: () => location.reload() } }, 'Reintentar'))));
const tema = () => { const o = document.documentElement.dataset.theme === 'dark'; $('tema').textContent = o ? 'Tema claro' : 'Tema oscuro'; };
$('tema').onclick = () => { const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; try { localStorage.setItem('dn-tema', t); } catch {} tema(); };
$('cual').onchange = async v => { try { await traer(v.target.value); await ruta(); } catch (x) { falla(x); } };
$('salto').onclick = v => { v.preventDefault(); M.focus(); };
$('cerrar').onclick = () => $('panel').close(); $('panel').onclick = v => { if (v.target === $('panel')) $('panel').close(); };
addEventListener('hashchange', () => { if ($('panel').open) $('panel').close(); ruta(true).catch(falla); });
const esperaTit = api('/api/titulares').then(t => { S.tit = t; }, () => { S.tit = []; });
tema();
try { const s = await api('/api/estado'); S.listo = s.listo; await traer(location.hash.split('/')[1]); await ruta(); if (s.activo) seguir(); } catch (x) { falla(x); }
