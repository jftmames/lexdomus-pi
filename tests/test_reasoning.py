"""Contrato de deliberación. Todo el material de prueba es ficticio."""
from pathlib import Path
import os

import pytest

from app.pipeline import analyze_clause
from app.reasoning import evaluate_choice, build_reasoning
from lex_domus.rag_pipeline import load_policy
from tests.test_gate import ABUSIVA_ES


def review(data, key):
    return evaluate_choice(data, key, load_policy())


def test_three_unranked_lines_have_references_and_objections():
    data = analyze_clause(ABUSIVA_ES, "ES")
    block = data["reasoning"]
    assert block["source"] == "rules"
    assert [l["id"] for l in block["lines"]] == ["reserve", "limit", "redraft"]
    for line in block["lines"]:
        assert "EEE" not in line and "score" not in line
        assert line["steps"] and line["objection"] and line["proposal"]
        assert all(r["ref_url"].startswith("https://") for r in line["references"])
    assert block["lines"][0]["references"][0]["ref_url"].endswith("#a14")
    assert block["lines"][1]["references"][0]["ref_url"].endswith("#a43")


def test_selected_support_only_and_no_hidden_exemption():
    data = analyze_clause(ABUSIVA_ES, "ES")
    first, second, whole = [review(data, key) for key in ("reserve", "limit", "redraft")]
    assert first["EEE"]["J"] < second["EEE"]["J"] < whole["EEE"]["J"]
    assert first["EEE"]["P"] < whole["EEE"]["P"]
    assert first["EEE"]["detail"]["preguntas"] == len(data["per_node"])
    assert "renuncia moral general" in second["EEE"]["detail"]["flags_sin_remedio"]
    assert second["gate"]["status"] == "NO_CONCLUYENTE"
    assert whole["gate"]["status"] == "OK"
    with pytest.raises(ValueError):
        review(data, "invented")


def test_outside_scope_and_no_evidence_are_not_scored():
    data = analyze_clause("Las partes acuerdan cooperar de buena fe.", "ES")
    assert data["reasoning"]["lines"] == []
    with pytest.raises(ValueError):
        review(data, "redraft")
    data = analyze_clause(ABUSIVA_ES, "ES")
    for item in data["per_node"]:
        item["retrieval"]["citations"] = []
    assert not build_reasoning(data, ABUSIVA_ES, "ES")["lines"]


def test_missing_jurisdictional_support_cannot_be_overridden():
    data = analyze_clause("The Author grants a worldwide license for future works.", "US")
    assert all(review(data, l["id"])["gate"]["status"] == "NO_CONCLUYENTE"
               for l in data["reasoning"]["lines"])


def test_review_does_not_repeat_generation_or_append_a_second_analysis(monkeypatch):
    data = analyze_clause(ABUSIVA_ES, "ES")
    path = Path(os.environ["LEXDOMUS_LEDGER"])
    before = path.read_bytes()
    def forbidden(*args):
        raise AssertionError("El proveedor no debe recibir la segunda petición")
    monkeypatch.setattr("app.writer_llm.draft_opinion_llm", forbidden)
    again = analyze_clause(ABUSIVA_ES, "ES", review_only=True)
    assert again["reasoning"]["case_id"] == data["reasoning"]["case_id"]
    assert path.read_bytes() == before
    assert analyze_clause(ABUSIVA_ES + " Modificada.", "ES", review_only=True)["reasoning"]["case_id"] != data["reasoning"]["case_id"]


def test_generative_arguments_cannot_set_sources_or_grades():
    data = analyze_clause(ABUSIVA_ES, "ES", review_only=True)
    case = data["reasoning"]["case_id"]
    data["engine"] = "LLM"
    data["opinion"]["deliberation"] = {key: "El argumento del modelo se limita al supuesto " + key
                                       for key in ("reserve", "limit", "redraft")}
    block = build_reasoning(data, ABUSIVA_ES, "ES")
    assert block["source"] == "llm" and block["case_id"] == case
    assert all("argument" in line for line in block["lines"])
    data["opinion"]["deliberation"] = {"reserve": "incompleto"}
    assert build_reasoning(data, ABUSIVA_ES, "ES")["source"] == "rules"
