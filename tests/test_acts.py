"""Actos humanos en el registro: primera lectura, segunda lectura y firma.

El registro guarda la huella y la decisión de cada acto, exige el orden
cuando conserva el acto anterior y no admite texto libre.
"""
import hashlib
import json

import pytest

from app import acts
from app.acts import ActRefused, record_act
from app.pipeline import analyze_clause
from metrics_eee.logger import verify_chain
from tests.test_gate import ABUSIVA_ES

CASE = "a" * 64 + "-redraft"


def h(seed):
    return hashlib.sha256(seed.encode()).hexdigest()


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    path = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(acts, "LEDGER_PATH", path)
    return path


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_full_circuit_is_chained_and_keeps_no_free_text(ledger):
    first = record_act(CASE, "primera_lectura", "remitir", h("uno"))
    second = record_act(CASE, "segunda_lectura", "aceptar", h("dos"), h("uno"))
    signed = record_act(CASE, "firma", "firmar", h("tres"), h("dos"))
    assert [r["status"] for r in (first, second, signed)] == ["ok", "ok", "ok"]
    assert first["prev_known"] is None
    assert second["prev_known"] is True and signed["prev_known"] is True
    assert verify_chain(str(ledger))
    saved = rows(ledger)
    assert [r["kind"] for r in saved] == ["primera_lectura", "segunda_lectura", "firma"]
    assert saved[2]["prev_hash"] == second["hash"] and saved[2]["hash"] == signed["hash"]
    # Solo huellas y decisiones: ningún campo para texto ni para nombres.
    allowed = {"type", "dossier", "kind", "decision", "digest", "prev_digest", "prev_known",
               "ts", "prev_hash", "hash"}
    assert all(set(r) == allowed for r in saved)


def test_no_signature_without_an_accepted_second_reading(ledger):
    record_act(CASE, "primera_lectura", "remitir", h("uno"))
    record_act(CASE, "segunda_lectura", "rechazar", h("dos"), h("uno"))
    with pytest.raises(ActRefused):
        record_act(CASE, "firma", "firmar", h("tres"), h("dos"))
    # Firmar directamente sobre la primera lectura salta la segunda.
    with pytest.raises(ActRefused):
        record_act(CASE, "firma", "firmar", h("tres"), h("uno"))
    # Una firma sin antecedente no es un acto válido.
    with pytest.raises(ValueError):
        record_act(CASE, "firma", "firmar", h("tres"))
    assert len(rows(ledger)) == 2


def test_no_second_reading_over_a_first_reading_that_did_not_remit(ledger):
    record_act(CASE, "primera_lectura", "suspender", h("uno"))
    with pytest.raises(ActRefused):
        record_act(CASE, "segunda_lectura", "aceptar", h("dos"), h("uno"))
    # El antecedente tiene que ser del mismo expediente.
    record_act(CASE, "primera_lectura", "remitir", h("otro"))
    with pytest.raises(ActRefused):
        record_act("b" * 64 + "-limit", "segunda_lectura", "aceptar", h("dos"), h("otro"))


def test_unknown_previous_act_is_recorded_as_not_checked(ledger):
    # El registro de una instancia es temporal: puede no conservar el acto anterior.
    out = record_act(CASE, "firma", "firmar", h("tres"), h("perdido"))
    assert out["status"] == "ok" and out["prev_known"] is False
    assert rows(ledger)[0]["prev_known"] is False


def test_signature_is_a_single_act(ledger):
    record_act(CASE, "primera_lectura", "remitir", h("uno"))
    record_act(CASE, "segunda_lectura", "aceptar", h("dos"), h("uno"))
    done = record_act(CASE, "firma", "no_firmar", h("tres"), h("dos"))
    # Repetir el mismo envío devuelve la misma constancia y no añade nada.
    again = record_act(CASE, "firma", "no_firmar", h("tres"), h("dos"))
    assert again["hash"] == done["hash"] and again["repeated"] is True
    assert len(rows(ledger)) == 3
    # Otra decisión de firma sobre la misma lectura no se admite.
    with pytest.raises(ActRefused):
        record_act(CASE, "firma", "firmar", h("cuatro"), h("dos"))
    # Una huella ya registrada no puede reutilizarse para otro acto.
    with pytest.raises(ActRefused):
        record_act(CASE, "segunda_lectura", "aceptar", h("uno"), h("dos"))
    assert len(rows(ledger)) == 3 and verify_chain(str(ledger))


def test_simultaneous_signatures_leave_one_and_an_intact_chain(ledger):
    from concurrent.futures import ThreadPoolExecutor
    record_act(CASE, "primera_lectura", "remitir", h("uno"))
    record_act(CASE, "segunda_lectura", "aceptar", h("dos"), h("uno"))

    def sign(i):
        try:
            return record_act(CASE, "firma", "firmar", h(f"firma-{i}"), h("dos"))["status"]
        except ActRefused:
            return "refused"

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(sign, range(24)))
    assert results.count("ok") == 1 and results.count("refused") == 23
    assert [r["kind"] for r in rows(ledger)].count("firma") == 1
    assert verify_chain(str(ledger))


@pytest.mark.parametrize("args", [
    ("con espacios", "firma", "firmar", "0" * 64, "1" * 64),
    (CASE, "aprobacion", "firmar", "0" * 64, "1" * 64),
    (CASE, "firma", "aceptar", "0" * 64, "1" * 64),
    (CASE, "firma", "firmar", "no-es-una-huella", "1" * 64),
    (CASE, "firma", "firmar", "0" * 64, "corta"),
    (CASE, "firma", "firmar", "0" * 64, "0" * 64),
    (CASE, "primera_lectura", "remitir", "0" * 64, "1" * 64),
])
def test_invalid_acts_are_rejected(ledger, args):
    with pytest.raises(ValueError):
        record_act(*args)
    assert not ledger.exists()


def test_disabled_log_writes_nothing(ledger, monkeypatch):
    monkeypatch.setenv("LEXDOMUS_LOG", "0")
    assert record_act(CASE, "primera_lectura", "remitir", h("uno")) == {"status": "disabled"}
    assert not ledger.exists()


def test_analysis_and_human_acts_share_one_verifiable_chain():
    from app.pipeline import LEDGER_PATH
    res = analyze_clause(ABUSIVA_ES, "ES")
    dossier = res["reasoning"]["case_id"] + "-redraft"
    out = record_act(dossier, "primera_lectura", "remitir", h("cadena-" + res["log"]["hash"]))
    saved = rows(LEDGER_PATH)
    assert saved[-2]["type"] == "analysis" and saved[-2]["hash"] == res["log"]["hash"]
    assert saved[-1]["type"] == "human_act" and saved[-1]["prev_hash"] == res["log"]["hash"]
    assert saved[-1]["hash"] == out["hash"]
    assert verify_chain(str(LEDGER_PATH))


def test_api_accepts_fingerprints_and_refuses_free_text(ledger):
    pytest.importorskip("fastapi")
    from fastapi import HTTPException
    from pydantic import ValidationError
    from api.main import ActIn, acts as endpoint

    first = {"dossier": CASE, "kind": "primera_lectura", "decision": "remitir", "digest": h("uno")}
    assert endpoint(ActIn(**first))["status"] == "ok"
    # Ni texto ni identificadores: cualquier campo de más se rechaza.
    for extra in ({"nota": "texto libre"}, {"autor": "AB"}, {"digest": "abc"},
                  {"kind": "aprobacion"}, {"dossier": "con espacios"}):
        with pytest.raises(ValidationError):
            ActIn(**{**first, **extra})
    with pytest.raises(HTTPException) as bad:
        endpoint(ActIn(**{**first, "digest": h("z"), "decision": "aceptar"}))
    assert bad.value.status_code == 422
    # El orden se exige cuando el registro conserva el acto anterior.
    second = {"dossier": CASE, "kind": "segunda_lectura", "decision": "devolver",
              "digest": h("dos"), "prev": h("uno")}
    assert endpoint(ActIn(**second))["status"] == "ok"
    with pytest.raises(HTTPException) as refused:
        endpoint(ActIn(dossier=CASE, kind="firma", decision="firmar", digest=h("tres"), prev=h("dos")))
    assert refused.value.status_code == 409
    assert len(rows(ledger)) == 2
