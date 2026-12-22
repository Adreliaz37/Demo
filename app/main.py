import csv
import io
import json
import logging
import os
import re
import threading
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as ErrorHTTP

from .analisis import MODELO, ErrorAnalisis, analizar
from .scraper import cargar_fuentes, raspar, titulares
from .seguridad import CABECERAS, Limite, proteger, verificar_clave

log = logging.getLogger("narrativa")
RAIZ = Path(__file__).resolve().parent
ESTATICOS = RAIZ / "static"
PUBLICADOS = RAIZ.parent / "publicados"  # análisis guardados en el repo: sobreviven a los reinicios
DATOS = Path(os.environ.get("DIR_DATOS", "datos"))
DATOS.mkdir(parents=True, exist_ok=True)
MAX_POR_MEDIO = int(os.environ.get("MAX_POR_MEDIO", "50"))
por_dia = Limite(int(os.environ.get("MAX_ANALISIS_DIA", "10")), 86_400)

app = FastAPI(title="Dos narrativas", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.middleware("http")(proteger)
candado = threading.Lock()
estado = {"activo": False, "paso": "", "error": "", "ultimo": ""}


class Peticion(BaseModel):
    tema: str = Field(min_length=3, max_length=200)


def _trabajo(tema: str):
    try:
        estado["paso"] = "Leyendo los sitios de noticias"
        notas, informe = raspar(MAX_POR_MEDIO)
        r = analizar(tema, notas, lambda p: estado.update(paso=p))
        ahora = datetime.now(timezone.utc)
        ident = ahora.strftime("%Y%m%d-%H%M%S")
        r |= {"id": ident, "tema": tema, "fecha": ahora.isoformat(), "modelo": MODELO,
              "recolectadas": len(notas), "medios": informe}
        (DATOS / f"{ident}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        estado["ultimo"] = ident
    except ErrorAnalisis as e:
        estado["error"] = str(e)
    except Exception:
        log.exception("falló el análisis")
        estado["error"] = "Falló el análisis. El detalle está en los logs de Render."
    finally:
        estado.update(activo=False, paso="")
        candado.release()


@app.post("/api/analizar", status_code=202, dependencies=[Depends(verificar_clave)])
def iniciar(p: Peticion):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(503, "Falta configurar ANTHROPIC_API_KEY en el servidor.")
    if not candado.acquire(blocking=False):
        raise HTTPException(409, "Ya hay un análisis en curso.")
    if por_dia.lleno("*"):
        candado.release()
        raise HTTPException(429, "Se alcanzó el máximo de análisis por día.")
    estado.update(activo=True, paso="Empezando", error="", ultimo="")
    threading.Thread(target=_trabajo, args=(p.tema.strip(),), daemon=True).start()
    return estado


@app.post("/api/probar-fuentes", dependencies=[Depends(verificar_clave)])
def probar_fuentes():
    """Lee pocas notas por medio para saber qué fuentes responden. No usa Claude."""
    if not candado.acquire(blocking=False):
        raise HTTPException(409, "Ya hay un análisis en curso.")
    try:
        return raspar(3)[1]
    finally:
        candado.release()


@app.get("/api/estado")
def ver_estado():
    return estado | {"listo": bool(os.environ.get("ANTHROPIC_API_KEY"))}


@app.get("/api/fuentes")
def fuentes():
    return [{"medio": f["medio"], "idioma": f["idioma"]} for f in cargar_fuentes()]


@app.get("/api/titulares")
def ver_titulares():
    return titulares()


def _archivos() -> dict[str, Path]:
    return {f.stem: f for d in (PUBLICADOS, DATOS) for f in d.glob("*.json")}


def _recientes(n: int = 50) -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) for _, f in sorted(_archivos().items(), reverse=True)[:n]]


def _leer(ident: str) -> dict:
    f = _archivos().get(ident)
    if not re.fullmatch(r"\d{8}-\d{6}", ident) or not f:
        raise HTTPException(404, "No existe ese análisis.")
    return json.loads(f.read_text(encoding="utf-8"))


@app.get("/api/analisis")
def listar():
    return [{"id": d["id"], "tema": d["tema"], "fecha": d["fecha"], "notas": len(d["notas"]), "mismo_hecho": bool(d.get("hechos"))} for d in _recientes()]


@app.get("/api/analisis/{ident}")
def leer(ident: str):
    return _leer(ident)


def _celda(v) -> str:
    s = "; ".join(v) if isinstance(v, list) else str(v)
    return "'" + s if s[:1] in "=+-@\t\r" and s else s  # Excel no debe leerlo como fórmula


@app.get("/api/analisis/{ident}/csv")
def descargar_csv(ident: str):
    d, b = _leer(ident), io.StringIO()
    w = csv.writer(b)
    base = ["id", "medio", "idioma", "titulo", "url", "fecha"]
    de_ficha = ["encuadre", "tono", "protagonistas", "afectados", "responsables", "voces_citadas", "palabras_clave", "omisiones", "resumen"]
    w.writerow(["hecho"] + base + de_ficha)
    for n in d["notas"]:
        w.writerow([_celda(n.get("hecho", ""))] + [_celda(n[c]) for c in base] + [_celda(n["ficha"][c]) for c in de_ficha])
    return Response("\ufeff" + b.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="narrativas-{ident}.csv"'})


def _sin_ids(texto: str) -> str:
    return re.sub(r" ?\((?:(?:en|es)\d+(?:, | y )?)+\)", "", texto)


def _base(req: Request) -> str:
    return os.environ.get("RENDER_EXTERNAL_URL", str(req.base_url)).rstrip("/")


@app.get("/feed.xml")
def rss(req: Request):
    base = _base(req)
    items = "".join(
        f"<item><title>{escape(d['tema'])}: {escape(d['comparacion']['titular'])}</title>"
        f"<link>{escape(base)}/#hoy/{d['id']}</link><guid isPermaLink=\"false\">{d['id']}</guid>"
        f"<pubDate>{format_datetime(datetime.fromisoformat(d['fecha']))}</pubDate>"
        f"<description>{escape(_sin_ids(d['comparacion']['narrativa_ingles']))} {escape(_sin_ids(d['comparacion']['narrativa_espanol']))}</description></item>"
        for d in _recientes(20))
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Dos narrativas</title>'
                    f"<link>{escape(base)}/</link><description>Cómo cuentan el mismo tema los medios en inglés y en español</description>"
                    f"<language>es</language>{items}</channel></rss>", media_type="application/rss+xml")


@app.get("/robots.txt")
def robots(req: Request):
    return Response(f"User-agent: *\nDisallow: /api/\nSitemap: {_base(req)}/sitemap.xml\n", media_type="text/plain")


@app.get("/sitemap.xml")
def mapa(req: Request):
    urls = "".join(f"<url><loc>{escape(_base(req))}{p}</loc></url>" for p in ("/", "/privacidad"))
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>',
                    media_type="application/xml")


@app.get("/salud")
def salud():
    return {"ok": True, "version": os.environ.get("RENDER_GIT_COMMIT", "")[:7]}


@app.api_route("/", methods=["GET", "HEAD"])
def inicio():
    return FileResponse(ESTATICOS / "index.html")


@app.get("/privacidad")
def privacidad():
    return FileResponse(ESTATICOS / "privacidad.html")


app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")


@app.exception_handler(ErrorHTTP)
def error_http(req: Request, e: ErrorHTTP):
    if req.url.path.startswith("/api/") or e.status_code != 404:
        return JSONResponse({"detail": e.detail}, e.status_code)
    return FileResponse(ESTATICOS / "404.html", 404)


@app.exception_handler(Exception)
def error_interno(_req: Request, _e: Exception):
    # Este manejador corre por fuera del middleware, así que lleva sus propias cabeceras.
    return JSONResponse({"detail": "Algo falló en el servidor. Intenta de nuevo."}, 500, CABECERAS)
