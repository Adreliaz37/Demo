import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import analisis, main, metodologia as m, scraper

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
        "medio": "X", "idioma": "es", "feeds": [f"http://127.0.0.1:{s.server_port}/feed"], "dominios": ["127.0.0.1"]}])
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
        if output_format is m.Seleccion:
            pre = "en" if "notas en inglés" in messages[0]["content"] else "es"
            r = m.Seleccion(ids=[f"{pre}{i}" for i in range(20)] + ["inventado"])
        elif output_format is m.Ficha:
            r = m.Ficha(resumen="r", encuadre="otro", explicacion_encuadre="e", tono="neutral", protagonistas=[],
                        afectados=[], responsables=[], voces_citadas=[], palabras_clave=[], omisiones=[],
                        citas=[m.Cita(texto="“hola  mundo”", por_que_importa="x"), m.Cita(texto="inventada", por_que_importa="x")])
        else:
            r = m.Comparacion(titular="t", narrativa_ingles="a", narrativa_espanol="b", vocabulario=[], coincidencias=[], limitaciones=[],
                              dimensiones=[m.Dimension(dimension="d", ingles="a", espanol="b", lectura="l", notas=["en1", "zz"])])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=r)


def _notas(en, es):
    return [dict(id=f"{l}{i}", medio="X", idioma=l, titulo="T", url="https://x", fecha="", texto="Dijo: hola mundo.")
            for l, k in (("en", en), ("es", es)) for i in range(k)]


def test_analisis():
    r = analisis.analizar("tema", _notas(6, 9), cliente=ClienteFalso())
    assert len(r["notas"]) == 6 + m.MAX_POR_IDIOMA
    assert [c["texto"] for c in r["notas"][0]["ficha"]["citas"]] == ["“hola  mundo”"]
    assert r["comparacion"]["dimensiones"][0]["notas"] == ["en1"]
    assert "texto" not in r["notas"][0]


def test_pocas_notas():
    with pytest.raises(analisis.ErrorAnalisis, match="2 en español"):
        analisis.analizar("tema", _notas(8, 2), cliente=ClienteFalso())


def test_api(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "DATOS", tmp_path)
    monkeypatch.setattr(main, "raspar", lambda _: (_notas(5, 5), []))
    monkeypatch.setattr(analisis.anthropic, "Anthropic", ClienteFalso)
    monkeypatch.setenv("CLAVE_ACCESO", "ñ1"); monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    c = TestClient(main.app)
    assert c.post("/api/analizar", json={"tema": "abc"}).status_code == 401
    assert c.post("/api/analizar", json={"tema": "abc"}, headers={"X-Clave": "ñ1".encode()}).status_code in (202, 401)
    monkeypatch.setenv("CLAVE_ACCESO", "k")
    main.candado.acquire(timeout=5); main.candado.release()
    assert c.post("/api/analizar", json={"tema": "abc"}, headers={"X-Clave": "k"}).status_code == 202
    for _ in range(50):
        if not c.get("/api/estado").json()["activo"]: break
        time.sleep(.05)
    ident = c.get("/api/estado").json()["ultimo"]
    assert len(c.get(f"/api/analisis/{ident}").json()["notas"]) == 10
    assert c.get("/api/analisis/../x").status_code == 404
