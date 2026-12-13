from pathlib import Path
from typing import List, Dict, Any, Optional
import json

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "policies" / "policy.yaml"

def load_policy() -> Dict[str, Any]:
    """Carga policies/policy.yaml. Si no se puede, devuelve una política mínima
    y lo indica en '_source' para que el resultado lo muestre."""
    try:
        import yaml  # type: ignore
        if POLICY_PATH.exists():
            data = yaml.safe_load(POLICY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data:
                data["_source"] = "policies/policy.yaml"
                return data
    except Exception:
        pass
    # Política mínima por defecto
    return {"_source": "default (policies/policy.yaml no encontrado o vacío)",
            "sources": {"allowed": ["BOE", "EUR-Lex", "WIPO/OMPI", "USC (Cornell/LII)"]},
            "rag": {"thresholds": {"min_citations": 2, "require_pinpoint": True}}}

def _allowed(policy: Dict[str, Any], meta: Dict[str, Any]) -> bool:
    allow = set((policy.get("sources", {}) or {}).get("allowed", []))
    if not allow:
        return True
    src = (meta or {}).get("source", "")
    return (src in allow) if src else True

# Normas que pueden citarse para cada jurisdicción objetivo.
_APPLICABLE = {"ES": {"ES", "EU", "INT"}, "EU": {"EU", "INT"}, "US": {"US", "INT"}, "INT": {"INT"}}


def _applicable(jurisdiction: Optional[str], meta: Dict[str, Any]) -> bool:
    allowed = _APPLICABLE.get(jurisdiction or "")
    jur = (meta or {}).get("jurisdiction")
    return True if (not allowed or not jur) else jur in allowed


def _pinpointed(meta: Dict[str, Any]) -> bool:
    label = (meta or {}).get("ref_label") or ""
    return bool((meta or {}).get("pinpoint")) and "(general)" not in label and "considerandos" not in label


def _official(meta: Dict[str, Any]) -> bool:
    # Los *_excerpt son resúmenes redactados a mano, no texto oficial.
    return "_excerpt#" not in str((meta or {}).get("doc_id", ""))


def source_required_answer(question: str,
                           jurisdiction: Optional[str] = None,
                           policy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Recupera citas y aplica política: fuentes permitidas, jurisdicción
    aplicable, texto oficial y, si policy lo exige, cita con artículo concreto.
    """
    policy = policy or load_policy()
    require_pin = (((policy.get("rag", {}) or {}).get("thresholds", {}) or {}).get("require_pinpoint", False))
    try:
        from .retriever import retrieve_candidates
        cands = retrieve_candidates(question, k=60) or []
    except Exception:
        cands = []

    filtered = [
        c for c in cands
        if _allowed(policy, c.get("meta", {}))
        and _applicable(jurisdiction, c.get("meta", {}))
        and _official(c.get("meta", {}))
        and (_pinpointed(c.get("meta", {})) or not require_pin)
    ][:6]
    status = "OK" if filtered else "NO_EVIDENCE"
    return {"status": status, "citations": filtered}

