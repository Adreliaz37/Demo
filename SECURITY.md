# Seguridad

Para reportar un problema, escribe al responsable del repositorio; no abras un issue público.

| Control | Dónde |
|---|---|
| CSP estricta, sin scripts ni estilos en línea y sin terceros (fuentes propias) | `app/seguridad.py` |
| HSTS, nosniff, anti-iframe, Referrer, Permissions, COOP y CORP | `app/seguridad.py` |
| Contenido externo insertado como texto, nunca como HTML | `app/static/app.js` |
| Clave de acceso en tiempo constante, 8 fallos por IP cada 15 min | `app/seguridad.py` |
| CSRF: la clave viaja en una cabecera propia y no hay cookies | `app/seguridad.py` |
| 120 solicitudes por minuto por IP, envíos de hasta 16 KB | `app/seguridad.py` |
| Un análisis a la vez y tope diario, para cuidar el saldo | `app/main.py` |
| SSRF: solo dominios de `fuentes.csv`, revisados en cada redirección; tope de 5 MB | `app/scraper.py` |
| `robots.txt` respetado y pausa entre peticiones | `app/scraper.py` |
| Texto de las notas tratado como datos en los prompts; citas verificadas contra el original | `app/metodologia.py`, `app/analisis.py` |
| CSV protegido contra fórmulas | `app/main.py` |
| Errores sin detalles internos | `app/main.py` |
| Pruebas, dependencias vulnerables, análisis estático y secretos en cada cambio | `.github/workflows/ci.yml` |
| Actualización de dependencias | `.github/dependabot.yml` |

Pendiente, se activa fuera del código: *Secret scanning* y *Push protection* en GitHub, protección de la rama `main`, límite de gasto mensual en la consola de Anthropic. Los contadores viven en memoria y se reinician con el servidor.
