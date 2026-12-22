import json
import logging
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .analisis import MODELO, ErrorAnalisis, analizar
from .scraper import cargar_fuentes, raspar

log = logging.getLogger("narrativa")
DATOS = Path(os.environ.get("DIR_DATOS", "datos"))
DATOS.mkdir(parents=True, exist_ok=True)
MAX_POR_MEDIO = int(os.environ.get("MAX_POR_MEDIO", "30"))

app = FastAPI(title="Dos narrativas", docs_url=None, redoc_url=None, openapi_url=None)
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


def verificar_clave(x_clave: str):
    # Cada análisis gasta saldo de Anthropic: sin clave de acceso no se ejecuta.
    clave = os.environ.get("CLAVE_ACCESO", "")
    if not clave:
        raise HTTPException(503, "Falta configurar CLAVE_ACCESO en el servidor.")
    if not secrets.compare_digest(x_clave.encode(), clave.encode()):
        raise HTTPException(401, "Clave de acceso incorrecta.")


@app.post("/api/analizar", status_code=202)
def iniciar(p: Peticion, x_clave: str = Header(default="")):
    verificar_clave(x_clave)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(503, "Falta configurar ANTHROPIC_API_KEY en el servidor.")
    if not candado.acquire(blocking=False):
        raise HTTPException(409, "Ya hay un análisis en curso.")
    estado.update(activo=True, paso="Empezando", error="", ultimo="")
    threading.Thread(target=_trabajo, args=(p.tema.strip(),), daemon=True).start()
    return estado


@app.post("/api/probar-fuentes")
def probar_fuentes(x_clave: str = Header(default="")):
    """Lee pocas notas por medio para saber qué fuentes responden. No usa Claude."""
    verificar_clave(x_clave)
    if not candado.acquire(blocking=False):
        raise HTTPException(409, "Ya hay un análisis en curso.")
    try:
        return raspar(3)[1]
    finally:
        candado.release()


@app.get("/api/estado")
def ver_estado():
    return estado


@app.get("/api/fuentes")
def fuentes():
    return [{"medio": f["medio"], "idioma": f["idioma"]} for f in cargar_fuentes()]


@app.get("/api/analisis")
def listar():
    salida = []
    for f in sorted(DATOS.glob("*.json"), reverse=True)[:50]:
        d = json.loads(f.read_text(encoding="utf-8"))
        salida.append({"id": d["id"], "tema": d["tema"], "fecha": d["fecha"], "notas": len(d["notas"])})
    return salida


@app.get("/api/analisis/{ident}")
def leer(ident: str):
    if not re.fullmatch(r"\d{8}-\d{6}", ident) or not (f := DATOS / f"{ident}.json").exists():
        raise HTTPException(404, "No existe ese análisis.")
    return json.loads(f.read_text(encoding="utf-8"))


@app.get("/salud")
def salud():
    return {"ok": True}


@app.get("/")
def inicio():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
