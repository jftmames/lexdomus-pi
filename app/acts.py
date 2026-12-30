"""Actos humanos en el registro encadenado.

El registro guardaba lo que produce la máquina. Aquí se añade lo que decide
cada persona: primera lectura, segunda lectura y firma del titular.

Solo se guarda la huella del acto y la decisión tomada. El servidor no recibe
el texto de las revisiones ni los identificadores de quienes intervienen.
"""
import json
import os
import re
import threading
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from app.pipeline import LEDGER_PATH
from metrics_eee.logger import append_log

# Decisiones posibles en cada acto.
KINDS = {
    "primera_lectura": {"remitir", "devolver", "rechazar", "suspender"},
    "segunda_lectura": {"aceptar", "devolver", "rechazar", "suspender"},
    "firma": {"firmar", "no_firmar"},
}

# Cada paso exige que el anterior haya terminado de una manera concreta:
# no hay segunda lectura sin una primera remitida, ni firma sin una segunda
# lectura que acepte.
REQUIRES = {
    "segunda_lectura": ("primera_lectura", "remitir"),
    "firma": ("segunda_lectura", "aceptar"),
}

_HEX = re.compile(r"[0-9a-f]{64}")
_DOSSIER = re.compile(r"[A-Za-z0-9_.\-]{1,120}")


# Comprobar lo que consta y anotar el acto es una sola operación.
_LOCK = threading.Lock()


class ActRefused(Exception):
    """El registro conserva un acto anterior que no permite este paso."""


def _acts(path: Path) -> Iterator[Dict[str, Any]]:
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if isinstance(rec, dict) and rec.get("type") == "human_act":
                yield rec


def _storage() -> str:
    # En Vercel y Render el fichero vive lo que vive la instancia.
    return "instance" if (os.getenv("VERCEL") == "1" or os.getenv("RENDER")) else "file"


def record_act(dossier: str, kind: str, decision: str, digest: str,
               prev: Optional[str] = None) -> Dict[str, Any]:
    """Añade un acto humano al registro encadenado.

    - ValueError: la petición no es un acto válido.
    - ActRefused: el registro conserva el acto anterior y no permite este paso.

    Si el servidor no conserva el acto anterior (el registro de las instancias
    es temporal), el acto se anota igualmente con 'prev_known': False. El
    registro dice así lo que no ha podido comprobar.
    """
    if not isinstance(dossier, str) or not _DOSSIER.fullmatch(dossier):
        raise ValueError("Identificador de expediente no válido.")
    if kind not in KINDS:
        raise ValueError("Acto desconocido.")
    if decision not in KINDS[kind]:
        raise ValueError("Decisión no válida para este acto.")
    if not isinstance(digest, str) or not _HEX.fullmatch(digest):
        raise ValueError("La huella debe ser un SHA-256 en hexadecimal.")
    required = REQUIRES.get(kind)
    if required and prev is None:
        raise ValueError("Este acto debe indicar la huella del acto anterior.")
    if not required and prev is not None:
        raise ValueError("La primera lectura no tiene acto anterior.")
    if prev is not None and (not isinstance(prev, str) or not _HEX.fullmatch(prev)):
        raise ValueError("La huella del acto anterior debe ser un SHA-256 en hexadecimal.")
    if prev == digest:
        raise ValueError("Un acto no puede ser su propio antecedente.")

    if os.getenv("LEXDOMUS_LOG", "1") == "0":
        return {"status": "disabled"}

    with _LOCK:
        return _check_and_append(Path(LEDGER_PATH), dossier, kind, decision, digest, prev)


def _check_and_append(path: Path, dossier: str, kind: str, decision: str, digest: str,
                      prev: Optional[str]) -> Dict[str, Any]:
    required = REQUIRES.get(kind)
    same, previous, sibling = None, None, None
    for rec in _acts(path):
        if rec.get("digest") == digest:
            same = rec
        if prev is not None and rec.get("digest") == prev:
            previous = rec
        if kind == "firma" and rec.get("kind") == "firma" and rec.get("prev_digest") == prev:
            sibling = rec

    # Repetir el mismo envío no añade un segundo acto.
    if same is not None:
        if (same.get("dossier"), same.get("kind"), same.get("decision")) != (dossier, kind, decision):
            raise ActRefused("Esa huella ya consta en el registro para otro acto.")
        return {"status": "ok", "hash": same.get("hash"), "prev_known": same.get("prev_known"),
                "storage": _storage(), "repeated": True}

    prev_known = None
    if required:
        prev_known = previous is not None
        if previous is not None:
            if previous.get("dossier") != dossier:
                raise ActRefused("El acto anterior pertenece a otro expediente.")
            if (previous.get("kind"), previous.get("decision")) != required:
                raise ActRefused("El acto anterior no permite este paso.")
    # La firma es un acto único: no se repite ni se corrige sobre la misma lectura.
    if sibling is not None:
        raise ActRefused("Ya consta una decisión de firma sobre esa segunda lectura.")

    record = {"type": "human_act", "dossier": dossier, "kind": kind, "decision": decision,
              "digest": digest, "prev_digest": prev, "prev_known": prev_known}
    try:
        h = append_log(str(path), record)
    except Exception as e:
        return {"status": "error", "reason": f"{type(e).__name__}: {e}"}
    return {"status": "ok", "hash": h, "prev_known": prev_known, "storage": _storage()}
