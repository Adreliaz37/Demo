# Dos narrativas

Recolecta noticias en inglés y en español y compara cómo narran el mismo tema.

1. **Recolección** (`app/scraper.py`): lee el RSS de cada medio en `fuentes.json` y extrae el texto. Respeta `robots.txt`. El RSS trae las notas recientes, no el archivo histórico.
2. **Selección**: Claude elige las notas que tratan el tema. Mínimo 10 en total y 4 por idioma; si no las hay, avisa en lugar de rellenar.
3. **Fichas**: Claude analiza cada nota (encuadre, tono, protagonistas, voces, palabras, omisiones). Se descartan las citas que no aparecen literalmente en el texto.
4. **Comparación** entre los dos grupos, con enlaces a las notas que sustentan cada punto.

No usa TF-IDF ni conteo de palabras. **La metodología completa está en `app/metodologia.py`.**

## Variables

| Variable | Uso |
|---|---|
| `ANTHROPIC_API_KEY` | Llave de Anthropic. Se pone en Render, nunca en el repo. |
| `CLAVE_ACCESO` | Contraseña para lanzar análisis, porque cada uno gasta saldo. |
| `MODELO_CLAUDE` | Opcional. Por defecto `claude-opus-5-6`. |
| `MAX_POR_MEDIO` | Opcional. Notas por medio, 30 por defecto. |
| `DIR_DATOS` | Opcional. Carpeta de resultados, `datos` por defecto. |

En el plan gratuito de Render el disco se borra al reiniciar o redesplegar, y con él los análisis guardados. Para conservarlos hace falta un disco persistente (plan de pago) y apuntar `DIR_DATOS` a él.

## Uso local

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
CLAVE_ACCESO=prueba uvicorn app.main:app --reload
```

Pruebas: `pip install pytest && pytest`.
