from typing import Dict, Any, List


def _thresholds(policy: Dict[str, Any]) -> Dict[str, float]:
    th = (policy or {}).get("eee_gate", {}) or {}
    return {"T": th.get("min_T", 4.5), "J": th.get("min_J", 4.0), "P": th.get("min_P", 4.0)}


def passes_thresholds(eee: Dict[str, float], policy: Dict[str, Any]) -> bool:
    th = _thresholds(policy)
    return all(float(eee.get(k, 0) or 0) >= v for k, v in th.items())


def apply_gate(result: Dict[str, Any], policy: Dict[str, Any]) -> Dict[str, Any]:
    """
    Si no pasa umbrales EEE o no hay citas suficientes, marca 'NO_CONCLUYENTE'
    y expone qué falta. No reescribe con LLM (mantiene disciplina 'source-required').
    """
    eee = result.get("EEE", {}) or {}
    min_cites = (((policy or {}).get("rag", {}) or {}).get("thresholds", {}) or {}).get("min_citations", 2)

    docs = set()
    for item in result.get("per_node", []):
        retr = item.get("retrieval", {}) or {}
        if retr.get("status") == "OK":
            for c in retr.get("citations", []) or []:
                docs.add((c.get("meta", {}) or {}).get("doc_id") or c.get("text", "")[:80])
    have_cites = len(docs)

    motivos: List[str] = []
    if result.get("in_scope") is False:
        motivos.append("la cláusula no contiene una cesión o licencia de derechos de propiedad intelectual")
    if eee.get("error"):
        motivos.append(f"no se pudo calcular EEE ({eee['error']})")
    for k, v in _thresholds(policy).items():
        val = float(eee.get(k, 0) or 0)
        if val < v:
            motivos.append(f"EEE.{k}={val:g} < {v:g}")
    if have_cites < min_cites:
        motivos.append(f"citas distintas={have_cites} < {min_cites}")
    sin_articulo = ((eee.get("detail") or {}).get("sin_articulo") or [])
    if sin_articulo and float(eee.get("J", 0) or 0) < _thresholds(policy)["J"]:
        motivos.append("sin norma aplicable para: " + " / ".join(sin_articulo))

    result["gate"] = {
        "status": "OK" if not motivos else "NO_CONCLUYENTE",
        "reason": None if not motivos else "; ".join(motivos),
    }
    return result
