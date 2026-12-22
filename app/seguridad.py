"""Cabeceras, límites y clave de acceso."""
import os
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

CSP = "; ".join([
    "default-src 'none'", "script-src 'self'", "style-src 'self'", "font-src 'self'", "img-src 'self' data:",
    "connect-src 'self'", "manifest-src 'self'", "base-uri 'none'", "form-action 'self'",
    "frame-ancestors 'none'", "object-src 'none'",
])
CABECERAS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000",
}
MAX_CUERPO = 16_000


class Limite:
    """Máximo de eventos por clave en una ventana de tiempo, en memoria."""
    def __init__(self, maximo: int, ventana: int):
        self.maximo, self.ventana = maximo, ventana
        self.eventos, self.candado = defaultdict(deque), threading.Lock()

    def lleno(self, clave: str, sumar: bool = True) -> bool:
        ahora = time.monotonic()
        with self.candado:
            if len(self.eventos) > 10_000:  # evita crecer sin fin
                self.eventos = defaultdict(deque, {k: v for k, v in self.eventos.items()
                                                   if v and ahora - v[-1] < self.ventana})
            cola = self.eventos[clave]
            while cola and ahora - cola[0] > self.ventana:
                cola.popleft()
            if len(cola) >= self.maximo:
                return True
            if sumar:
                cola.append(ahora)
            return False


api = Limite(120, 60)
fallos = Limite(8, 900)
fallos_todos = Limite(100, 900)


def ip(req: Request) -> str:
    # En Render hay tres saltos antes de la app. Se cuenta desde la derecha porque
    # lo que el cliente escribe en la cabecera queda siempre a la izquierda.
    saltos = [x.strip() for x in req.headers.get("x-forwarded-for", "").split(",") if x.strip()]
    return saltos[-3] if len(saltos) >= 3 else (req.client.host if req.client else "?")


def verificar_clave(req: Request):
    """La clave va en una cabecera propia, que un formulario de otro sitio no puede enviar (CSRF)."""
    clave = os.environ.get("CLAVE_ACCESO", "")
    if not clave:
        raise HTTPException(503, "Falta configurar CLAVE_ACCESO en el servidor.")
    quien = ip(req)
    if fallos.lleno(quien, sumar=False) or fallos_todos.lleno("*", sumar=False):
        raise HTTPException(429, "Demasiados intentos. Espera 15 minutos.")
    if not secrets.compare_digest(req.headers.get("x-clave", "").encode(), clave.encode()):
        fallos.lleno(quien)
        fallos_todos.lleno("*")
        raise HTTPException(401, "Clave de acceso incorrecta.")


async def proteger(req: Request, siguiente):
    r = None
    if req.method == "POST":
        largo = req.headers.get("content-length", "")
        if not largo.isdigit():
            r = JSONResponse({"detail": "Falta el tamaño del envío."}, 411)
        elif int(largo) > MAX_CUERPO:
            r = JSONResponse({"detail": "Envío demasiado grande."}, 413)
    if r is None and req.url.path.startswith("/api/") and api.lleno(ip(req)):
        r = JSONResponse({"detail": "Demasiadas solicitudes. Espera un minuto."}, 429, {"Retry-After": "60"})
    if r is None:
        r = await siguiente(req)
    for k, v in CABECERAS.items():
        r.headers[k] = v
    if req.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    elif "cache-control" not in r.headers:
        r.headers["Cache-Control"] = "public, max-age=604800" if req.url.path.endswith(".woff2") else "no-cache"
    return r
