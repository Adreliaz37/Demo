"""Llamadas a Claude: emparejar hechos, codificar cada nota y comparar."""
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


def emparejar(cliente, tema: str, notas: list[dict]) -> list[dict]:
    """Hechos candidatos con notas en los dos idiomas."""
    por_id = {n["id"]: n for n in notas}
    lista = "\n\n".join(f"[{n['id']}] {n['medio']} (casa: {n['casa']}) | {n['fecha']} | {n['titulo']}\n{n['texto'][:400]}" for n in notas)
    r = _pedir(cliente, m.EMPAREJAR.format(tema=tema, maximo=m.MAX_CANDIDATOS, lado=m.MAX_POR_LADO, lista=lista), m.Emparejamiento)
    usados, hechos = set(), []
    for c in r.hechos[:m.MAX_CANDIDATOS]:
        lados = {}
        for idioma, ids in (("en", c.en), ("es", c.es)):
            lados[idioma] = [i for i in dict.fromkeys(ids)
                             if i in por_id and por_id[i]["idioma"] == idioma and i not in usados][:m.MAX_POR_LADO]
        if lados["en"] and lados["es"]:
            usados.update(lados["en"] + lados["es"])
            casas = [{por_id[i]["casa"] for i in lado} for lado in lados.values()]
            hechos.append({"hecho": c.hecho, "misma_casa": len(casas[0] | casas[1]) == 1,
                           "notas": [por_id[i] for i in lados["en"] + lados["es"]]})
    return hechos


def confirmar(cliente, candidato: dict) -> dict | None:
    """Lee los textos completos: confirma que es el mismo hecho y compara. None si no lo es."""
    textos = "\n\n".join(f'<nota id="{n["id"]}" medio="{n["medio"]}" idioma="{IDIOMAS[n["idioma"]]}">\n'
                         f'<titulo>{n["titulo"]}</titulo>\n{n["texto"]}\n</nota>' for n in candidato["notas"])
    h = _pedir(cliente, m.HECHO.format(notas=textos), m.Hecho).model_dump()
    if not h.pop("mismo_hecho"):
        return None
    return h | {"misma_casa": candidato["misma_casa"], "notas": [n["id"] for n in candidato["notas"]]}


def codificar(cliente, tema: str, nota: dict) -> dict:
    ficha = _pedir(cliente, m.CODIFICACION.format(
        tema=tema, medio=nota["medio"], idioma=IDIOMAS[nota["idioma"]],
        titulo=nota["titulo"], texto=nota["texto"]), m.Ficha).model_dump()
    # Solo se conservan las citas que de verdad están en la nota.
    ficha["citas"] = [c for c in ficha["citas"] if cita_literal(c["texto"], nota["texto"])]
    return ficha


def analizar(tema: str, notas: list[dict], avisar=lambda _: None, cliente=None) -> dict:
    cliente = cliente or anthropic.Anthropic()
    avisar(f"Buscando hechos cubiertos en ambos idiomas entre {len(notas)} notas")
    candidatos = emparejar(cliente, tema, notas)
    avisar(f"Confirmando {len(candidatos)} hechos con los textos completos")
    hechos = []
    # Primero casas distintas; una misma casa en los dos idiomas solo entra si faltan notas para el mínimo.
    for misma_casa in (False, True):
        grupo = [c for c in candidatos if c["misma_casa"] == misma_casa]
        with ThreadPoolExecutor(max_workers=4) as ex:
            nuevos = [h for h in ex.map(lambda c: confirmar(cliente, c), grupo[:m.MAX_HECHOS]) if h]
        for h in nuevos:
            if not misma_casa or sum(len(x["notas"]) for x in hechos) < m.MIN_NOTAS:
                hechos.append(h)
    por_id = {n["id"]: n for n in notas}
    elegidas = [por_id[i] for h in hechos for i in h["notas"]]
    elegidas.sort(key=lambda n: n["idioma"])
    if len(elegidas) < m.MIN_NOTAS:
        halladas = " Hechos encontrados: " + "; ".join(h["hecho"] for h in hechos) + "." if hechos else ""
        raise ErrorAnalisis(
            f"Hoy solo hay {len(elegidas)} notas sobre «{tema}» que cubran el mismo hecho en ambos idiomas, y se "
            f"necesitan {m.MIN_NOTAS}.{halladas} Prueba un tema más amplio o «todas las noticias».")
    de_hecho = {i: h["hecho"] for h in hechos for i in h["notas"]}
    avisar(f"Analizando {len(elegidas)} notas una por una")
    with ThreadPoolExecutor(max_workers=4) as ex:
        fichas = list(ex.map(lambda n: codificar(cliente, tema, n), elegidas))
    # No se guarda ni se republica el texto completo, solo el enlace y el análisis.
    resultado = [{k: n[k] for k in ("id", "medio", "idioma", "titulo", "url", "fecha")} | {"hecho": de_hecho[n["id"]], "ficha": f}
                 for n, f in zip(elegidas, fichas)]
    avisar("Comparando las narrativas")
    comp = _pedir(cliente, m.COMPARACION.format(
        tema=tema, hechos=json.dumps(hechos, ensure_ascii=False, indent=1), fichas=json.dumps(resultado, ensure_ascii=False, indent=1)), m.Comparacion).model_dump()
    validos = {n["id"] for n in resultado}
    for d in comp["dimensiones"]:
        d["notas"] = [i for i in d["notas"] if i in validos]
    return {"hechos": hechos, "notas": resultado, "comparacion": comp}
