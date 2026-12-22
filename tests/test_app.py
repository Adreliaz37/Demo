import re
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import feedparser
import pytest
from fastapi.testclient import TestClient

from app import analisis, main, metodologia as m, scraper, seguridad

PARRAFO = "<p>" + "La comunidad se reunió en la plaza para hablar del tema. " * 20 + "</p>"


@pytest.fixture
def sitio(monkeypatch):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            base = f"http://127.0.0.1:{self.server.server_port}"
            if self.path == "/robots.txt":
                c = "User-agent: *\nDisallow: /privado"
            elif self.path == "/feed":
                ligas = ["/nota1", "/nota1?utm=x", "/privado/x", "/corta", "/fuera"]
                c = "<rss version='2.0'><channel>" + "".join(
                    f"<item><title>T</title><link>{base}{l}</link></item>" for l in ligas) + "</channel></rss>"
            elif self.path == "/fuera":
                self.send_response(302); self.send_header("Location", "http://localhost/otro"); self.end_headers(); return
            elif self.path == "/corta":
                c = "<html><body><p>Video</p></body></html>"
            else:
                c = f"<html><body><article><h1>T</h1>{PARRAFO}</article></body></html>"
            self.send_response(200); self.end_headers(); self.wfile.write(c.encode())
        def log_message(self, *a): pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(scraper, "PAUSA", 0)
    monkeypatch.setattr(scraper, "cargar_fuentes", lambda: [{
        "medio": "X", "casa": "X", "idioma": "es", "feeds": [f"http://127.0.0.1:{s.server_port}/feed"], "dominios": ["127.0.0.1"]}])
    yield
    s.shutdown()


def test_scraper(sitio):
    notas, inf = scraper.raspar()
    assert [n["url"].rsplit("/", 1)[1] for n in notas] == ["nota1"]
    assert notas[0]["id"] == "es1" and "plaza" in notas[0]["texto"]
    assert any("robots" in e for e in inf[0]["errores"])
    assert any("dominio no permitido" in e for e in inf[0]["errores"])


def test_idioma():
    assert scraper.detectar_idioma("El alcalde de la ciudad dijo que los fondos llegan") == "es"
    assert scraper.detectar_idioma("The mayor of the city said that funds in Los Angeles") == "en"


def test_dominios():
    assert scraper.dominio_permitido("https://www.bbc.com/x", ["bbc.com"])
    assert not scraper.dominio_permitido("https://malbbc.com/x", ["bbc.com"])
    assert not scraper.dominio_permitido("file:///etc/passwd", ["bbc.com"])


class ClienteFalso:
    """Sustituye la red de Anthropic solo en las pruebas."""
    def __init__(self): self.beta = SimpleNamespace(messages=self)
    def parse(self, output_format, messages, **_):
        if output_format is m.Emparejamiento:
            r = m.Emparejamiento(hechos=[m.Candidato(hecho=f"h{i}", en=[f"en{i}"], es=[f"es{i}", "inventado"]) for i in range(9)]
                                 + [m.Candidato(hecho="repetido", en=["en0"], es=["es0"])])
        elif output_format is m.Hecho:
            r = m.Hecho(mismo_hecho='id="en1"' not in messages[0]["content"], hecho="h", relacion="cobertura propia", en_ingles="a",
                        en_espanol="b", diferencia="d", solo_ingles=[], solo_espanol=[])
        elif output_format is m.Ficha:
            r = m.Ficha(resumen="r", encuadre="otro", explicacion_encuadre="e", tono="neutral", protagonistas=[],
                        afectados=[], responsables=[], voces_citadas=[], palabras_clave=[], omisiones=[],
                        citas=[m.Cita(texto="“hola  mundo”", por_que_importa="x"), m.Cita(texto="inventada", por_que_importa="x")])
        else:
            r = m.Comparacion(titular="t", narrativa_ingles="a", narrativa_espanol="b", vocabulario=[], coincidencias=[], limitaciones=[],
                              dimensiones=[m.Dimension(dimension="d", ingles="a", espanol="b", lectura="l", notas=["en1", "zz"])])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=r)


def _notas(en, es):
    return [dict(id=f"{l}{i}", medio="X", casa=l, idioma=l, titulo="T", url="https://x", fecha="", texto="Dijo: hola mundo.")
            for l, k in (("en", en), ("es", es)) for i in range(k)]


def test_analisis():
    r = analisis.analizar("tema", _notas(6, 9), cliente=ClienteFalso())
    ids = [n["id"] for n in r["notas"]]
    # en1 no se confirmó como mismo hecho; es6-es8 no tienen pareja en inglés
    assert ids == [f"en{i}" for i in (0, 2, 3, 4, 5)] + [f"es{i}" for i in (0, 2, 3, 4, 5)]
    assert all({i[:2] for i in h["notas"]} == {"en", "es"} for h in r["hechos"])
    assert [c["texto"] for c in r["notas"][0]["ficha"]["citas"]] == ["“hola  mundo”"]
    assert r["comparacion"]["dimensiones"][0]["notas"] == []
    assert "texto" not in r["notas"][0]


def test_misma_casa_solo_completa():
    notas = _notas(6, 6)
    for n in notas:
        if n["id"][2:] in "0234":  # estas parejas son de una sola casa
            n["casa"] = "Z"
    with pytest.raises(analisis.ErrorAnalisis, match="solo hay 8 notas"):
        analisis.analizar("tema", [n for n in notas if n["id"][2:] != "0"], cliente=ClienteFalso())
    notas += [n | {"id": n["id"][:2] + k, "casa": n["idioma"]} for n in _notas(1, 1) for k in "678"]
    r = analisis.analizar("tema", notas, cliente=ClienteFalso())
    # 5, 6, 7 y 8 son de casas distintas (8 notas): basta una pareja de la misma casa
    assert len(r["hechos"]) == 5 and [h["misma_casa"] for h in r["hechos"]] == [False] * 4 + [True]


def test_pocas_notas():
    with pytest.raises(analisis.ErrorAnalisis, match="solo hay 2 notas"):
        analisis.analizar("tema", _notas(8, 2), cliente=ClienteFalso())


@pytest.fixture
def web(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DATOS", tmp_path)
    monkeypatch.setattr(main, "raspar", lambda _: (_notas(6, 6), []))
    monkeypatch.setattr(main, "por_dia", seguridad.Limite(1, 60))
    for n, m_ in (("api", 500), ("fallos", 8), ("fallos_todos", 100)):
        monkeypatch.setattr(seguridad, n, seguridad.Limite(m_, 60))
    monkeypatch.setattr(analisis.anthropic, "Anthropic", ClienteFalso)
    monkeypatch.setenv("CLAVE_ACCESO", "k"); monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    return TestClient(main.app)


def _correr(c):
    assert c.post("/api/analizar", json={"tema": "=abc"}, headers={"X-Clave": "k"}).status_code == 202
    for _ in range(100):
        if not c.get("/api/estado").json()["activo"]: break
        time.sleep(.05)
    main.candado.acquire(timeout=5); main.candado.release()
    return c.get("/api/estado").json()["ultimo"]


def test_flujo_completo(web, monkeypatch):
    monkeypatch.setattr(main, 'PUBLICADOS', main.DATOS)
    ident = _correr(web)
    assert len(web.get(f"/api/analisis/{ident}").json()["notas"]) == 10
    csv_ = web.get(f"/api/analisis/{ident}/csv").text
    assert csv_.count("https://x") == 10
    x = feedparser.parse(web.get("/feed.xml").text)
    assert not x.bozo and x.entries[0].title == "=abc: t"
    assert web.post("/api/analizar", json={"tema": "abc"}, headers={"X-Clave": "k"}).status_code == 429  # tope diario


def test_clave(web):
    codigos = [web.post("/api/analizar", json={"tema": "abc"}, headers={"X-Clave": "mal"}).status_code for _ in range(9)]
    assert codigos == [401] * 8 + [429]
    assert web.post("/api/probar-fuentes", headers={"X-Clave": "k"}).status_code == 429


def test_limites(web, monkeypatch):
    assert web.post("/api/analizar", content=b"x" * 20_000).status_code == 413
    monkeypatch.setattr(seguridad, "api", seguridad.Limite(2, 60))
    assert [web.get("/api/estado").status_code for _ in range(3)] == [200, 200, 429]


def test_cabeceras_y_paginas(web):
    for ruta, codigo in (("/", 200), ("/privacidad", 200), ("/no-existe", 404), ("/api/analisis/x", 404),
                         ("/static/app.js", 200), ("/static/../main.py", 404), ("/robots.txt", 200), ("/sitemap.xml", 200)):
        r = web.get(ruta)
        assert r.status_code == codigo, ruta
        assert "unsafe" not in r.headers["content-security-policy"] and r.headers["x-frame-options"] == "DENY"


def test_sin_codigo_en_linea():
    for f in main.ESTATICOS.glob("*.html"):
        h = f.read_text(encoding="utf-8")
        assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]*src=)", h), f.name
    assert "innerHTML" not in (main.ESTATICOS / "app.js").read_text(encoding="utf-8")


def test_formulas_csv():
    assert main._celda("=1+1") == "'=1+1" and main._celda(["a", "b"]) == "a; b"


def test_fuentes_csv():
    fs = scraper.cargar_fuentes()
    assert {f["idioma"] for f in fs} == {"en", "es"} and all(f["feeds"] and f["dominios"] for f in fs)


def test_publicados_validos(web):
    for x in web.get("/api/analisis").json():
        assert web.get(f"/api/analisis/{x['id']}/csv").status_code == 200
    assert main._sin_ids("a (en1, es2) b (es3 y en4).") == "a b."


def test_mapa_y_pagina():
    from app import scraper
    mapa = b"""<urlset><url><loc>https://a.com/x</loc><news:news><news:publication_date>2026-12-22T17:23:10-05:00</news:publication_date>
    <news:title>Uno &amp; dos</news:title></news:news></url></urlset>"""
    n = scraper._leer(mapa, "https://a.com/mapa")[0]
    assert (n.link, n.title, n.published_parsed.tm_hour) == ("https://a.com/x", "Uno & dos", 22)
    pagina = b"""<!DOCTYPE html><a href="/2026/12/22/nota?x=1"><b>Un titular con largo suficiente</b></a>
    <a href="/2026/12/22/nota">Un titular con largo suficiente</a><a href="/acerca">Acerca de nosotros y del equipo</a>"""
    assert [x.link for x in scraper._leer(pagina, "https://a.com/tema")] == ["https://a.com/2026/12/22/nota"]
