/* Incentivos, adaptados de Wiradhany, Parry y Aru (2026), doi.org/10.1038/s41562-026-02500-w.
   El marco: elegimos comparando la recompensa esperada con el costo del esfuerzo, y la recompensa
   inmediata y sin esfuerzo va subiendo el peso de ese costo. La fórmula y los números de aquí son
   una adaptación de diseño nuestra, no valores del paper, y no miden la capacidad de nadie.
     utilidad = valor - k * esfuerzo
   k sale de lo que la persona reporta: cuánto le pesó frente a lo que se esperaba. */
export const NIVELES = [
  { id: 1, nombre: 'Una mirada', min: 4, notas: 1, puntos: 1, esfuerzo: 1.5, valor: 3, largo: 60, pide: 'Lee una nota y di, con tus palabras, qué problema cuenta y quién lo causa.' },
  { id: 2, nombre: 'Contraste', min: 10, notas: 2, puntos: 3, esfuerzo: 3, valor: 4, largo: 140, pide: 'Lee una nota en inglés y otra en español. Explica una diferencia y qué frase te la mostró.' },
  { id: 3, nombre: 'Síntesis', min: 20, notas: 4, puntos: 6, esfuerzo: 4.5, valor: 4.5, largo: 280, pide: 'Lee cuatro notas y escribe tu propia conclusión antes de ver la de Claude.' },
];
const LLAVE = 'dn-lectura';
export function cargar() {
  try { const d = JSON.parse(localStorage.getItem(LLAVE)); if (Array.isArray(d?.hechas)) return { hechas: d.hechas, borrador: d.borrador ?? null }; } catch {}
  return { hechas: [], borrador: null };
}
export function guardar(d) { try { localStorage.setItem(LLAVE, JSON.stringify(d)); return true; } catch { return false; } }
export function borrar() { try { localStorage.removeItem(LLAVE); } catch {} }
export const nivel = i => NIVELES.find(n => n.id === i);
export function peso(hechas) {
  const u = hechas.slice(-5); // solo lo reciente: el peso puede bajar
  return u.length ? u.reduce((s, h) => s + h.peso / nivel(h.nivel).esfuerzo, 0) / u.length : 1;
}
export function sugerido(hechas) {
  if (!hechas.length) return 1; // la entrada siempre es corta
  const k = peso(hechas);
  const valor = n => { const v = hechas.filter(h => h.nivel === n.id).slice(-3); return v.length ? v.reduce((s, h) => s + h.valio, 0) / v.length : n.valor; };
  const tope = Math.max(...hechas.map(h => h.nivel)) + 1; // de un escalón a la vez
  return [...NIVELES].reverse().find(n => n.id <= tope && valor(n) - k * n.esfuerzo > 0)?.id ?? 1;
}
export const puntos = hechas => hechas.reduce((s, h) => s + nivel(h.nivel).puntos, 0);
