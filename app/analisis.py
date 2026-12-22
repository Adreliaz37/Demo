"""Llamadas a Claude: seleccionar, codificar cada nota y comparar."""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

import anthropic
from pydantic import ValidationError

from . import metodologia as m

MODELO = os.environ.get("MODELO_CLAUDE", "claude-opus-5-6")
IDIOMAS = {"en": "inglés", "es": "español"}


class ErrorAnalisis(Exception):
    """Mensaje apto para mostrarse a la persona usuaria."""


def _pedir(cliente, prompt: str, formato):
    for intento in range(2):  # el esquema puede fallar una vez; reenviar suele bastar
        try:
            r = cliente.beta.messages.parse(
                model=MODELO, max_tokens=16000, system=m.BASE,
                output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                messages=[{"role": "user", "content": prompt}], output_format=formato,
            )
        except (ValidationError, json.JSONDecodeError):
            continue
        except anthropic.AuthenticationError as e:
            raise ErrorAnalisis("Anthropic rechazó la llave. Revisa ANTHROPIC_API_KEY en Render.") from e
        except anthropic.RateLimitError as e:
            raise ErrorAnalisis("Anthropic: límite de uso alcanzado. Intenta más tarde.") from e
        except anthropic.APIStatusError as e:
            raise ErrorAnalisis(f"Anthropic respondió con error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise ErrorAnalisis("No se pudo conectar con Anthropic.") from e
        if r.stop_reason == "end_turn" and r.parsed_output is not None:
            return r.parsed_output
        if r.stop_reason == "refusal":
            raise ErrorAnalisis("Claude declinó analizar este contenido.")
    raise ErrorAnalisis("Claude no devolvió un resultado completo.")


def _normal(s: str) -> str:
    s = s.translate(str.maketrans("“”«»‘’", "\"\"\"\"''"))
    return re.sub(r"\s+", " ", s).strip(" \"'.…").lower()


def cita_literal(cita: str, texto: str) -> bool:
    return bool(_normal(cita)) and _normal(cita) in _normal(texto)


def seleccionar(cliente, tema: str, notas: list[dict], idioma: str) -> list[dict]:
    propias = {n["id"]: n for n in notas if n["idioma"] == idioma}
    if not propias:
        return []
    lista = "\n\n".join(f"[{n['id']}] {n['medio']} | {n['titulo']}\n{n['texto'][:400]}" for n in propias.values())
    r = _pedir(cliente, m.SELECCION.format(tema=tema, idioma=IDIOMAS[idioma],
                                         maximo=m.MAX_POR_IDIOMA, lista=lista), m.Seleccion)
    ids = [i for i in dict.fromkeys(r.ids) if i in propias]
    return [propias[i] for i in ids[:m.MAX_POR_IDIOMA]]


def codificar(cliente, tema: str, nota: dict) -> dict:
    ficha = _pedir(cliente, m.CODIFICACION.format(
        tema=tema, medio=nota["medio"], idioma=IDIOMAS[nota["idioma"]],
        titulo=nota["titulo"], texto=nota["texto"]), m.Ficha).model_dump()
    # Solo se conservan las citas que de verdad están en la nota.
    ficha["citas"] = [c for c in ficha["citas"] if cita_literal(c["texto"], nota["texto"])]
    return ficha


def analizar(tema: str, notas: list[dict], avisar=lambda _: None, cliente=None) -> dict:
    cliente = cliente or anthropic.Anthropic()
    avisar(f"Buscando el tema entre {len(notas)} notas")
    en, es = (seleccionar(cliente, tema, notas, i) for i in ("en", "es"))
    if min(len(en), len(es)) < m.MIN_POR_IDIOMA or len(en) + len(es) < m.MIN_NOTAS:
        raise ErrorAnalisis(
            f"Hoy solo hay {len(en)} notas en inglés y {len(es)} en español sobre «{tema}». "
            f"Se necesitan {m.MIN_NOTAS} en total y {m.MIN_POR_IDIOMA} por idioma. Prueba un tema más amplio.")
    elegidas = en + es
    avisar(f"Analizando {len(elegidas)} notas una por una")
    with ThreadPoolExecutor(max_workers=4) as ex:
        fichas = list(ex.map(lambda n: codificar(cliente, tema, n), elegidas))
    # No se guarda ni se republica el texto completo, solo el enlace y el análisis.
    resultado = [{k: n[k] for k in ("id", "medio", "idioma", "titulo", "url", "fecha")} | {"ficha": f}
                 for n, f in zip(elegidas, fichas)]
    avisar("Comparando las narrativas")
    comp = _pedir(cliente, m.COMPARACION.format(
        tema=tema, fichas=json.dumps(resultado, ensure_ascii=False, indent=1)), m.Comparacion).model_dump()
    validos = {n["id"] for n in resultado}
    for d in comp["dimensiones"]:
        d["notas"] = [i for i in d["notas"] if i in validos]
    return {"notas": resultado, "comparacion": comp}
