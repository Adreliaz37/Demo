"""Recolección: lee los RSS de cada medio y extrae el texto de cada nota."""
import csv
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import feedparser
import httpx
import trafilatura

AGENTE = "NarrativaBot/1.0"
FUENTES = Path(__file__).resolve().parent.parent / "fuentes.csv"
MIN_CARACTERES = 500
PAUSA = 0.5  # segundos entre peticiones al mismo medio
MAX_BYTES = 5_000_000


@dataclass
class Nota:
    id: str
    medio: str
    idioma: str
    titulo: str
    url: str
    fecha: str
    texto: str


def cargar_fuentes() -> list[dict]:
    """Una fila por medio; feeds y dominios separados por espacios."""
    with FUENTES.open(encoding="utf-8-sig", newline="") as f:
        return [{"medio": x["medio"], "idioma": x["idioma"],
                 "feeds": x["feeds"].split(), "dominios": x["dominios"].split()} for x in csv.DictReader(f)]


def detectar_idioma(texto: str) -> str:
    """Distingue inglés de español por sus palabras funcionales."""
    palabras = re.findall(r"[a-záéíóúñ]+", texto.lower())
    en = sum(p in {"the", "and", "of", "to", "in", "is", "for", "with", "was"} for p in palabras)
    es = sum(p in {"el", "la", "de", "que", "los", "las", "en", "y", "del", "por"} for p in palabras)
    return "es" if es > en else "en"


def dominio_permitido(url: str, dominios: list[str]) -> bool:
    partes = urlsplit(url)
    host = (partes.hostname or "").lower()
    return partes.scheme in ("http", "https") and any(
        host == d or host.endswith("." + d) for d in dominios
    )


def _descargar(cliente: httpx.Client, url: str, dominios: list[str]) -> bytes:
    """GET que valida el dominio en cada redirección y limita el tamaño."""
    for _ in range(5):
        if not dominio_permitido(url, dominios):
            raise ValueError(f"dominio no permitido: {urlsplit(url).hostname}")
        with cliente.stream("GET", url) as r:
            if r.is_redirect:
                url = urljoin(url, r.headers["location"])
                continue
            r.raise_for_status()
            cuerpo = b""
            for trozo in r.iter_bytes():
                cuerpo += trozo
                if len(cuerpo) > MAX_BYTES:
                    raise ValueError("respuesta demasiado grande")
            return cuerpo
    raise ValueError("demasiadas redirecciones")


class Robots:
    def __init__(self, cliente: httpx.Client, dominios: list[str]):
        self.cliente, self.dominios, self.cache = cliente, dominios, {}

    def permite(self, url: str) -> bool:
        p = urlsplit(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self.cache:  # si no se puede leer robots.txt, falla y la nota se omite
            rp = RobotFileParser()
            try:
                rp.parse(_descargar(self.cliente, base + "/robots.txt", self.dominios)
                         .decode("utf-8", "replace").splitlines())
            except httpx.HTTPStatusError as e:
                # Sin robots.txt (4xx) se permite; con error del servidor, no.
                if e.response.status_code < 500:
                    rp.allow_all = True
                else:
                    raise
            self.cache[base] = rp
        return self.cache[base].can_fetch(AGENTE, url)


def _leer_feeds(cliente: httpx.Client, fuente: dict) -> tuple[list, list[str]]:
    entradas, errores = [], []
    for feed in fuente["feeds"]:
        try:
            # El RSS puede vivir en otro host (p. ej. feeds.bbci.co.uk).
            xml = _descargar(cliente, feed, fuente["dominios"] + [urlsplit(feed).hostname])
            nuevas = feedparser.parse(xml).entries
            if not nuevas:
                errores.append(f"{feed}: el feed no trae notas")
            entradas += nuevas
        except (httpx.HTTPError, ValueError) as e:
            errores.append(f"{feed}: {e}")
    return entradas, errores


def _limpiar_url(url: str) -> str:
    return url.split("#")[0].split("?")[0]


def _raspar_fuente(fuente: dict, maximo: int) -> tuple[list[Nota], dict]:
    informe = {"medio": fuente["medio"], "idioma": fuente["idioma"],
               "en_feed": 0, "extraidas": 0, "errores": []}
    notas, vistas = [], set()
    dominios = fuente["dominios"]
    with httpx.Client(headers={"User-Agent": AGENTE}, timeout=20) as cliente:
        entradas, informe["errores"] = _leer_feeds(cliente, fuente)
        informe["en_feed"] = len(entradas)
        robots = Robots(cliente, dominios)
        for entrada in entradas:
            if len(notas) >= maximo:
                break
            url = _limpiar_url(entrada.get("link", ""))
            if url in vistas or not dominio_permitido(url, dominios):
                continue
            vistas.add(url)
            try:
                if not robots.permite(url):
                    informe["errores"].append(f"{url}: robots.txt no lo permite")
                    continue
                html = _descargar(cliente, url, dominios)
            except (httpx.HTTPError, ValueError) as e:
                informe["errores"].append(f"{url}: {e}")
                continue
            finally:
                time.sleep(PAUSA)
            texto = trafilatura.extract(html, url=url, include_comments=False) or ""
            if len(texto) < MIN_CARACTERES:  # página con otra estructura: segunda pasada, más amplia
                texto = trafilatura.extract(html, url=url, include_comments=False, favor_recall=True) or ""
            if len(texto) < MIN_CARACTERES:  # videos, galerías, muros de pago
                continue
            if detectar_idioma(texto) != fuente["idioma"]:  # p. ej. notas de La Voz en el feed general
                continue
            notas.append(Nota("", fuente["medio"], fuente["idioma"],
                              entrada.get("title", "").strip(), url,
                              entrada.get("published", ""), texto))
    informe["extraidas"] = len(notas)
    return notas, informe


def raspar(maximo_por_medio: int = 30) -> tuple[list[dict], list[dict]]:
    """Devuelve (notas, informe por medio). Los medios se leen en paralelo."""
    with ThreadPoolExecutor(max_workers=3) as ex:
        resultados = list(ex.map(lambda f: _raspar_fuente(f, maximo_por_medio), cargar_fuentes()))
    notas, vistas = [], set()
    for grupo, _ in resultados:
        for n in grupo:
            if n.url not in vistas:
                vistas.add(n.url)
                n.id = f"{n.idioma}{len(notas) + 1}"
                notas.append(asdict(n))
    return notas, [informe for _, informe in resultados]


_cache = {"hora": 0.0, "notas": []}
_candado = threading.Lock()


def titulares(por_medio: int = 12, vigencia: int = 900) -> list[dict]:
    """Titulares de ahora, solo del RSS. Se guardan 15 minutos para no cargar a los medios."""
    def leer(fuente):
        with httpx.Client(headers={"User-Agent": AGENTE}, timeout=10) as cliente:
            entradas, _ = _leer_feeds(cliente, fuente | {"feeds": fuente["feeds"][:2]})
        salida, vistas = [], set()
        for x in entradas:
            url, titulo = _limpiar_url(x.get("link", "")), x.get("title", "").strip()
            resumen = re.sub(r"<[^>]+>", " ", x.get("summary", ""))[:600]
            if (not titulo or url in vistas or not dominio_permitido(url, fuente["dominios"])
                    or detectar_idioma(f"{titulo} {resumen}") != fuente["idioma"]):
                continue
            vistas.add(url)
            salida.append({"medio": fuente["medio"], "idioma": fuente["idioma"], "titulo": titulo, "url": url,
                           "fecha": time.strftime("%Y-%m-%dT%H:%M:%SZ", x.published_parsed) if x.get("published_parsed") else ""})
        return salida[:por_medio]

    with _candado:
        if time.time() - _cache["hora"] > vigencia:
            with ThreadPoolExecutor(max_workers=6) as ex:
                nuevas = [n for grupo in ex.map(leer, cargar_fuentes()) for n in grupo]
            if nuevas:
                _cache["notas"] = sorted(nuevas, key=lambda n: n["fecha"], reverse=True)
            # Si nadie respondió se reintenta en un minuto, no en cada visita.
            _cache["hora"] = time.time() if nuevas else time.time() - vigencia + 60
        return _cache["notas"]
