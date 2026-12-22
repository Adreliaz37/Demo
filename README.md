# Dos narrativas

Recolecta noticias en inglés y en español y compara cómo narran el mismo tema.

1. **Recolección** (`app/scraper.py`): lee el RSS de cada medio en `fuentes.csv` y extrae el texto. Si un medio no ofrece RSS, acepta su mapa de noticias o una página de sección. Respeta `robots.txt`. Son las notas recientes, no el archivo histórico.
2. **Mismo hecho**: solo entran sucesos concretos publicados en inglés y en español. Claude los propone y luego los confirma leyendo los textos completos; también marca si una nota es traducción de la otra. Entran primero los hechos cubiertos por casas editoriales distintas; los de una misma casa (Sun-Times y La Voz, BBC News y BBC Mundo) solo completan el mínimo. Mínimo 10 notas en total; si no las hay, avisa en lugar de rellenar.
3. **Fichas**: Claude analiza cada nota (encuadre, tono, protagonistas, voces, palabras, omisiones). Se descartan las citas que no aparecen literalmente en el texto.
4. **Comparación** hecho por hecho y luego entre los dos idiomas, con enlaces a las notas que sustentan cada punto.

No usa TF-IDF ni conteo de palabras. **La metodología completa está en `app/metodologia.py`.**

## Variables

| Variable | Uso |
|---|---|
| `ANTHROPIC_API_KEY` | Llave de Anthropic. Se pone en Render, nunca en el repo. |
| `CLAVE_ACCESO` | Contraseña para lanzar análisis, porque cada uno gasta saldo. |
| `MODELO_CLAUDE` | Opcional. Por defecto `claude-opus-5-6`. |
| `MAX_POR_MEDIO` | Opcional. Notas por medio, 50 por defecto. |
| `MAX_ANALISIS_DIA` | Opcional. Tope diario de análisis, 10 por defecto. |
| `DIR_DATOS` | Opcional. Carpeta de resultados, `datos` por defecto. |

En el plan gratuito de Render el disco se borra al reiniciar o redesplegar, y con él los análisis guardados. Para conservarlos hace falta un disco persistente (plan de pago) y apuntar `DIR_DATOS` a él.

Alternativa gratuita: descarga el JSON desde Comparar y guárdalo en `publicados/` con el nombre `<id>.json`. Lo que está ahí viaja con el código y no se borra.

## Incentivos de lectura

`app/static/lectura.js` adapta el marco de Wiradhany, Parry y Aru, *An effort recalibration framework for digital media use and cognition* (Nature Human Behaviour, 2026, doi:10.1038/s41562-026-02500-w). El texto completo es de pago: se trabajó con el resumen oficial y el comunicado de prensa. La fórmula `utilidad = valor - k * esfuerzo`, los niveles y los puntos son una adaptación de diseño propia, no valores del estudio, que es teórico.

- La recompensa llega al terminar y crece con la profundidad. Hojear no suma.
- La persona escribe su lectura antes de ver la de Claude.
- `k` sale de lo que cada quien reporta que le costó, y sirve para sugerir el siguiente nivel.
- Sin rachas, notificaciones, tablas de posiciones ni scroll infinito. Todo queda en el navegador.

## Seguridad

Controles y pendientes en `SECURITY.md`.

## Uso local

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
CLAVE_ACCESO=prueba uvicorn app.main:app --reload
```

Pruebas: `pip install pytest && pytest`.
