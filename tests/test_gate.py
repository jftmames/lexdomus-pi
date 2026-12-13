import json
import os

from app.pipeline import analyze_clause
from metrics_eee.logger import verify_chain

ABUSIVA_ES = ("El Autor renuncia a todos sus derechos morales sobre la Obra y cede en exclusiva, "
              "worldwide, todos los derechos en cualquier soporte conocido o por conocerse.")


def _citations(res):
    return [c for it in res["per_node"] for c in it["retrieval"]["citations"]]


def test_policy_is_loaded():
    res = analyze_clause(ABUSIVA_ES, "ES")
    assert res["policy_source"] == "policies/policy.yaml"


def test_citations_carry_article_and_link():
    res = analyze_clause(ABUSIVA_ES, "ES")
    cits = _citations(res)
    assert cits
    for c in cits:
        assert c["meta"].get("ref_url"), c["meta"]
        assert c["meta"].get("anchor") or c["meta"].get("ref_label"), c["meta"]


def test_moral_rights_question_cites_lpi_14():
    res = analyze_clause(ABUSIVA_ES, "ES")
    nodo = next(it for it in res["per_node"] if "morales" in it["node"]["pregunta"])
    refs = [c["meta"].get("anchor") for c in nodo["retrieval"]["citations"]]
    assert "LPI art. 14" in refs


def test_citations_respect_jurisdiction():
    res = analyze_clause("The Author grants a worldwide license for future works.", "US")
    assert all(c["meta"].get("jurisdiction") in ("US", "INT") for c in _citations(res))


def test_out_of_scope_is_not_conclusive():
    res = analyze_clause("Las partes acuerdan cooperar de buena fe.", "ES")
    assert res["gate"]["status"] == "NO_CONCLUYENTE"
    assert "no contiene una cesión" in res["gate"]["reason"]
    assert res["opinion"]["analysis_md"].startswith("**No concluyente.**")


def test_missing_norm_is_not_conclusive():
    # Para US, el corpus no tiene norma sobre territorio ni sobre obras futuras.
    res = analyze_clause("The Author grants a worldwide license for future works.", "US")
    assert res["gate"]["status"] == "NO_CONCLUYENTE"
    assert res["EEE"]["J"] < 4.0


def test_eee_depends_on_the_case():
    a = analyze_clause(ABUSIVA_ES, "ES")["EEE"]
    b = analyze_clause("The Author grants a worldwide license for future works.", "US")["EEE"]
    assert (a["T"], a["J"], a["P"]) != (b["T"], b["J"], b["P"])
    assert "error" not in a and "error" not in b


def test_questions_depend_on_the_clause():
    q1 = [it["node"]["pregunta"] for it in analyze_clause(ABUSIVA_ES, "ES")["per_node"]]
    q2 = [it["node"]["pregunta"] for it in analyze_clause(
        "Licencia no exclusiva en España por 3 años.", "ES")["per_node"]]
    assert q1 != q2
    assert any("morales" in q for q in q1) and not any("morales" in q for q in q2)


def test_alternative_answers_each_flag():
    res = analyze_clause(ABUSIVA_ES, "ES")
    alt = res["alternative_clause"]
    assert "LPI art. 14" in alt        # renuncia moral
    assert "LPI art. 43.5" in alt      # modalidades futuras
    assert "Anexo II" in alt           # territorio
    assert res["EEE"]["detail"]["flags_sin_remedio"] == []


def test_ledger_is_written_and_chained():
    path = os.environ["LEXDOMUS_LEDGER"]
    before = sum(1 for _ in open(path)) if os.path.exists(path) else 0
    r1 = analyze_clause(ABUSIVA_ES, "ES")
    r2 = analyze_clause("Licencia no exclusiva en España por 3 años.", "ES")
    assert r1["log"]["status"] == "ok" and r2["log"]["status"] == "ok"
    lines = open(path, encoding="utf-8").read().splitlines()
    assert len(lines) == before + 2
    assert json.loads(lines[-1])["prev_hash"] == r1["log"]["hash"]
    assert verify_chain(path)


def test_scorer_failure_is_visible(monkeypatch):
    import metrics_eee.scorer as scorer

    def boom(*a, **k):
        raise RuntimeError("fallo simulado")
    monkeypatch.setattr(scorer, "score_eee", boom)
    res = analyze_clause(ABUSIVA_ES, "ES")
    assert res["gate"]["status"] == "NO_CONCLUYENTE"
    assert "fallo simulado" in res["gate"]["reason"]
