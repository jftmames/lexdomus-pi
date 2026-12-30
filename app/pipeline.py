# app/pipeline.py — robusto para firmas variadas (SRA, flags, alt, EEE) y entornos Streamlit/Actions
from pathlib import Path
import sys, os

# Asegura que la raíz del repo esté en sys.path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def analyze_clause(clause: str, jurisdiction: str, *, review_only=False):
    """
    Orquesta el análisis: Inquiry -> RAG -> Flags -> Gate -> Opinión -> Alternativa -> EEE.
    Imports perezosos y dispatchers para soportar firmas distintas.
    """
    # --- Imports perezosos + fallbacks seguros ---
    try:
        from verdiktia.inquiry_engine import decompose_clause, in_scope
    except Exception:
        decompose_clause = None
        in_scope = None

    # RAG + Policy
    try:
        from lex_domus.rag_pipeline import (
            source_required_answer as _sra_real,
            load_policy as _load_policy_real,
        )
    except Exception:
        _sra_real = None
        _load_policy_real = None

    # Flags + alternativa (firmas variables según repo)
    try:
        from lex_domus.flagger import detect_flags as _df_real, propose_alternative as _pa_real
    except Exception:
        _df_real = None
        _pa_real = None

    # EEE (scoring) y puerta. Si fallan, el resultado lo dice (no hay valor por defecto).
    try:
        from metrics_eee.scorer import score_eee as _eee_real
        _eee_import_error = None
    except Exception as e:
        _eee_real = None
        _eee_import_error = f"{type(e).__name__}: {e}"
    from app.eee_gate import apply_gate

    # Recuperación anclada al artículo que cada pregunta declara aplicable
    try:
        from lex_domus.retriever import retrieve_by_reference
    except Exception:
        def retrieve_by_reference(_refs, k=3): return []

    # Logging de trazabilidad (ledger encadenado)
    try:
        from metrics_eee.logger import append_log
    except Exception:
        append_log = None

    # Redacción LLM (o MOCK)
    try:
        from app.writer_llm import draft_opinion_llm
    except Exception:
        def draft_opinion_llm(_clause, _jur, _per_node, _flags):
            return {
                "analysis_md": "*LLM no disponible (modo MOCK)*",
                "_engine": "MOCK",
                "_engine_reason": "writer_unavailable",
                "pros": [],
                "cons": [],
                "devils_advocate": {},
            }

    # --- Helpers: load_policy & fallbacks SRA/flags/alt/EEE ---
    def _safe_load_policy():
        if _load_policy_real:
            try:
                return _load_policy_real()
            except Exception:
                pass
        try:
            import yaml  # type: ignore
            policy_path = ROOT / "policies" / "policy.yaml"
            if policy_path.exists():
                return yaml.safe_load(policy_path.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {
            "_source": "default (no se pudo cargar policies/policy.yaml)",
            "sources": {"allowed": ["BOE", "EUR-Lex", "WIPO/OMPI", "USC (Cornell/LII)"]},
            "privacy": {"block_biometrics": True},
        }

    def _safe_sra(question: str, jurisdiction: str, policy: dict):
        try:
            from lex_domus.retriever import retrieve_candidates  # type: ignore
            cands = retrieve_candidates(question, k=6) or []
        except Exception:
            cands = []
        status = "OK" if cands else "NO_EVIDENCE"
        return {"status": status, "citations": cands}

    def _safe_detect_flags(_clause, _jur=None, _per_node=None):
        return []

    def _safe_propose_alt(_clause, _jur=None, _flags=None):
        return ""

    # --- Normalizadores/dispatchers ---
    def _normalize_retrieval(ret):
        if ret is None:
            return {"status": "NO_EVIDENCE", "citations": []}
        if isinstance(ret, list):
            return {"status": "OK" if ret else "NO_EVIDENCE", "citations": ret}
        if isinstance(ret, dict):
            status = ret.get("status")
            cits = ret.get("citations")
            if isinstance(cits, list) and status:
                return {"status": status, "citations": cits}
            if "results" in ret and isinstance(ret["results"], list):
                return {"status": "OK" if ret["results"] else "NO_EVIDENCE", "citations": ret["results"]}
            inferred = ret.get("items") or ret.get("data") or []
            if not isinstance(inferred, list):
                inferred = []
            st = status or ("OK" if inferred else "NO_EVIDENCE")
            return {"status": st, "citations": inferred}
        return {"status": "NO_EVIDENCE", "citations": []}

    def _sra_dispatch(sra_fn, question: str, jurisdiction: str, policy: dict):
        if sra_fn is None:
            return _normalize_retrieval(_safe_sra(question, jurisdiction, policy))
        for call in (
            lambda: sra_fn(question, jurisdiction=jurisdiction, policy=policy),
            lambda: sra_fn(question, jurisdiction, policy),
            lambda: sra_fn(question, policy=policy),
            lambda: sra_fn(question, policy),
            lambda: sra_fn(question),
        ):
            try:
                return _normalize_retrieval(call())
            except TypeError:
                continue
            except Exception:
                continue
        return _normalize_retrieval(_safe_sra(question, jurisdiction, policy))

    def _flags_dispatch(df_fn, clause: str, jurisdiction: str, per_node):
        if df_fn is None:
            return _safe_detect_flags(clause, jurisdiction, per_node)
        for call in (
            lambda: df_fn(clause, jurisdiction, per_node),
            lambda: df_fn(clause, jurisdiction),
            lambda: df_fn(clause, per_node),
            lambda: df_fn(clause),
            lambda: df_fn(text=clause, jurisdiction=jurisdiction, per_node=per_node),
        ):
            try:
                ret = call()
                return ret or []
            except TypeError:
                continue
            except Exception:
                continue
        return _safe_detect_flags(clause, jurisdiction, per_node)

    def _alt_dispatch(pa_fn, clause: str, jurisdiction: str, flags):
        if pa_fn is None:
            return _safe_propose_alt(clause, jurisdiction, flags)
        for call in (
            lambda: pa_fn(clause, jurisdiction, flags),
            lambda: pa_fn(clause, flags),
            lambda: pa_fn(clause, jurisdiction),
            lambda: pa_fn(clause),
            lambda: pa_fn(text=clause, jurisdiction=jurisdiction, flags=flags),
        ):
            try:
                ret = call()
                return ret or ""
            except TypeError:
                continue
            except Exception:
                continue
        return _safe_propose_alt(clause, jurisdiction, flags)

    # --- Policy ---
    policy = _safe_load_policy()

    # --- Flags (antes de descomponer: los riesgos detectados generan preguntas) ---
    flags = _flags_dispatch(_df_real, clause, jurisdiction, None) or []

    # --- Inquiry (descomposición) ---
    fallback_nodes = [{"pregunta": "Validez y alcance de la cláusula", "encaje_ref": "",
                       "motivo": "descomposición no disponible"}]
    if callable(decompose_clause):
        try:
            nodes = decompose_clause(clause, jurisdiction, flags)
        except TypeError:
            try:
                nodes = decompose_clause(clause, jurisdiction)
            except Exception:
                nodes = fallback_nodes
        except Exception:
            nodes = fallback_nodes
    else:
        nodes = fallback_nodes

    # --- RAG por nodo ---
    # 1) el artículo que la pregunta declara aplicable (encaje_ref);
    # 2) búsqueda BM25 con la pregunta y la cláusula (y, si no trae nada, solo la pregunta).
    per_node = []
    for node in nodes:
        if isinstance(node, dict):
            q_base = node.get("pregunta") or node.get("question") or ""
            refs = node.get("encaje_ref") or ""
        else:
            q_base, refs = str(node), ""
        anchored = retrieve_by_reference(refs, k=3) if refs else []
        # Pregunta + cláusula: los términos de la cláusula concretan la búsqueda.
        tries = [f"{q_base} {clause}".strip(), q_base]
        used_q = q_base
        retr = {"status": "NO_EVIDENCE", "citations": []}
        for q_try in tries:
            r = _sra_dispatch(_sra_real, q_try, jurisdiction, policy)
            # nos quedamos con el primer intento que traiga citas
            if r.get("status") == "OK" and r.get("citations"):
                retr = r
                used_q = q_try
                break
            # guarda el último intento incluso si no hay evidencia (para debug)
            retr = r
            used_q = q_try
        merged, seen = [], set()
        for c in anchored + (retr.get("citations") or []):
            key = (c.get("meta", {}) or {}).get("doc_id") or c.get("text", "")[:80]
            if key not in seen:
                seen.add(key)
                merged.append(c)
        merged = merged[:6]
        retr = {"status": "OK" if merged else "NO_EVIDENCE", "citations": merged}
        per_node.append({"node": node, "retrieval": retr, "used_query": used_q,
                         "anchored": len(anchored)})

    # --- Opinión LLM / MOCK ---
    if review_only:
        # Revisar la línea no genera otra consulta al proveedor ni duplica el registro.
        from app.writer_llm import _heuristic_analysis
        opinion = _heuristic_analysis(clause, jurisdiction, per_node, flags)
    else:
        opinion = draft_opinion_llm(clause, jurisdiction, per_node, flags) or {}
    engine = opinion.pop("_engine", "MOCK")
    engine_reason = opinion.pop("_engine_reason", "unknown")
    if "analysis_md" not in opinion and "analysis" in opinion:
        opinion["analysis_md"] = opinion.get("analysis")

    # --- Cláusula alternativa ---
    alternative = _alt_dispatch(_pa_real, clause, jurisdiction, flags) or ""

    # --- EEE: se calcula sobre el resultado real; si falla, se dice ---
    if _eee_real is None:
        score = {"T": 0.0, "J": 0.0, "P": 0.0, "error": _eee_import_error or "scorer no disponible"}
    else:
        try:
            score = _eee_real(per_node, flags, opinion, alternative, policy)
        except Exception as e:
            score = {"T": 0.0, "J": 0.0, "P": 0.0, "error": f"{type(e).__name__}: {e}"}

    result = {
        "engine": engine,
        "engine_reason": engine_reason,
        "per_node": per_node,
        "flags": flags,
        "gate": {},
        "opinion": opinion,
        "alternative_clause": alternative,
        "EEE": score,
        "policy_source": policy.get("_source", "policies/policy.yaml"),
        "in_scope": in_scope(clause) if callable(in_scope) else None,
    }

    # --- Puerta: OK solo si EEE supera los umbrales de policy.yaml y hay citas ---
    apply_gate(result, policy)
    enforce = ((policy or {}).get("eee_gate", {}) or {}).get("enforce_no_conclusion_if_insufficient", True)
    if enforce and result["gate"]["status"] != "OK":
        opinion["analysis_md"] = (
            f"**No concluyente.** {result['gate']['reason']}.\n\n"
            "Lo que sigue es material de trabajo para revisar, no un dictamen.\n\n"
            + (opinion.get("analysis_md") or "")
        )

    from app.reasoning import build_reasoning
    result["reasoning"] = build_reasoning(result, clause, jurisdiction)
    if review_only:
        return result

    # --- Ledger encadenado (sha256). Si no se puede escribir, el resultado lo dice ---
    result["log"] = _write_log(append_log, clause, jurisdiction, result)

    return result


# Las funciones de Vercel solo admiten escritura local en /tmp. Su alcance
# es la instancia, nunca un registro persistente y compartido entre réplicas.
_DEFAULT_LEDGER = (Path("/tmp/lexdomus/ledger.jsonl") if os.getenv("VERCEL") == "1"
                   else ROOT / "data" / "logs" / "ledger.jsonl")
LEDGER_PATH = Path(os.getenv("LEXDOMUS_LEDGER", str(_DEFAULT_LEDGER)))


def _write_log(append_log, clause, jurisdiction, result):
    if os.getenv("LEXDOMUS_LOG", "1") == "0":
        return {"status": "disabled"}
    if append_log is None:
        return {"status": "error", "reason": "metrics_eee.logger no disponible"}
    record = {
        # El registro guarda dos clases de entrada: análisis de la máquina y
        # actos humanos (app/acts.py). Cada una dice cuál es.
        "type": "analysis",
        "input": {"clause": clause, "jurisdiction": jurisdiction},
        "output": {
            "EEE": {k: result["EEE"].get(k) for k in ("T", "J", "P")},
            "flags": result["flags"],
            "gate": result["gate"],
            "case_id": result["reasoning"]["case_id"],
            "engine": result["engine"],
            "citations": [
                {"doc_id": (c.get("meta", {}) or {}).get("doc_id"),
                 "ref": (c.get("meta", {}) or {}).get("anchor") or (c.get("meta", {}) or {}).get("ref_label")}
                for it in result["per_node"] for c in it["retrieval"].get("citations", [])
            ],
        },
        "nodes": [it["node"] for it in result["per_node"]],
    }
    try:
        h = append_log(str(LEDGER_PATH), record)
        return {"status": "ok", "hash": h, "storage": "instance" if (os.getenv("VERCEL") == "1" or os.getenv("RENDER")) else "file"}
    except Exception as e:
        return {"status": "error", "reason": f"{type(e).__name__}: {e}"}
