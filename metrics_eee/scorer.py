"""EEE: tres medidas de 0 a 5 sobre el resultado real del pipeline.

- T (trazabilidad): de las citas en que se apoya el dictamen, qué parte se
  puede verificar: fuente permitida, artículo concreto y enlace, y texto
  oficial (no un extracto o resumen).
- J (justificación): de las preguntas que plantea la cláusula, en cuántas la
  evidencia contiene el artículo que la gobierna (encaje_ref). Las preguntas
  sin norma aplicable en el corpus cuentan como no justificadas.
- P (ponderación): si el dictamen contempla otra lectura (abogado del
  diablo) y si la alternativa propuesta responde a cada riesgo detectado.
"""
from typing import Dict, Any, List, Optional

# Citas por nodo en que se apoya el dictamen (igual que app/writer_llm.py).
CITED_PER_NODE = 2


def _cited(per_node: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for item in per_node or []:
        retr = (item or {}).get("retrieval", {}) or {}
        if retr.get("status") != "OK":
            continue
        for c in (retr.get("citations") or [])[:CITED_PER_NODE]:
            key = (c.get("meta", {}) or {}).get("doc_id") or c.get("text", "")[:80]
            if key not in seen:
                seen.add(key)
                out.append(c)
    return out


def _verifiable(c: Dict[str, Any], allowed: set) -> bool:
    meta = c.get("meta", {}) or {}
    label = meta.get("anchor") or meta.get("ref_label") or ""
    return bool(
        (not allowed or meta.get("source") in allowed)
        and label and "(general)" not in label and "considerandos" not in label
        and meta.get("ref_url")
        and "_excerpt#" not in str(meta.get("doc_id", ""))
    )


def _filled(v: Any) -> bool:
    return isinstance(v, str) and v.strip() not in ("", "-")


def score_eee(per_node: List[Dict[str, Any]],
              flags: Optional[List[str]] = None,
              opinion: Optional[Dict[str, Any]] = None,
              alternative: str = "",
              policy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from lex_domus.retriever import matches_reference
    from lex_domus.flagger import addressed_flags

    flags = flags or []
    opinion = opinion or {}
    allowed = set(((policy or {}).get("sources", {}) or {}).get("allowed", []) or [])

    # T
    cited = _cited(per_node)
    n_ver = sum(_verifiable(c, allowed) for c in cited)
    T = 5.0 * n_ver / len(cited) if cited else 0.0

    # J: cada pregunta debe apoyarse en el artículo que la gobierna. Una pregunta
    # sin encaje (el corpus no tiene la norma para esa jurisdicción) cuenta como
    # no justificada: el sistema no puede concluir sobre ella.
    nodos = [it for it in per_node or [] if isinstance(it.get("node"), dict)]
    anclados = [it for it in nodos if it["node"].get("encaje_ref")]
    con_ancla = [
        it for it in anclados
        if any(matches_reference(c, it["node"]["encaje_ref"])
               for c in (it.get("retrieval", {}) or {}).get("citations", []) or [])
    ]
    J = 5.0 * len(con_ancla) / len(nodos) if nodos else 0.0

    # P
    da = opinion.get("devils_advocate") or {}
    da_ok = 1.0 if (_filled(da.get("hipotesis")) and _filled(da.get("lectura"))) else 0.0
    alt_ok = 1.0 if _filled(alternative) else 0.0
    cubiertos = addressed_flags(flags, alternative)
    flags_ok = len(cubiertos) / len(flags) if flags else 1.0
    P = 5.0 * (da_ok + alt_ok + flags_ok) / 3

    return {
        "T": round(T, 2),
        "J": round(J, 2),
        "P": round(P, 2),
        "detail": {
            "citas_usadas": len(cited),
            "citas_verificables": n_ver,
            "preguntas": len(nodos),
            "preguntas_con_su_articulo": len(con_ancla),
            "sin_articulo": [it["node"].get("pregunta") for it in nodos if it not in con_ancla],
            "flags_sin_remedio": [f for f in flags if f not in cubiertos],
        },
    }
