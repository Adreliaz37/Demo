// Se carga antes de pintar para que no parpadee el tema.
try { const t = localStorage.getItem('dn-tema'); if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; } catch {}
if (!document.documentElement.dataset.theme) document.documentElement.dataset.theme = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
