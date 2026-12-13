import json
from pathlib import Path

from lex_domus.retriever import retrieve_candidates, retrieve_by_reference
from lex_domus.rag_pipeline import source_required_answer, load_policy

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = [json.loads(l) for l in (ROOT / "data" / "docs_chunks" / "chunks.jsonl").open(encoding="utf-8")]

NAV = ["Skip to main content", "Información sobre marcas", "Seleccionar redacción", "Subir",
       "Please help us improve", "Puestos de plantilla", "Ayúdenos a mejorar", "Cookies policy",
       "Quick search by citation", "U.S. Code Toolbox"]


def test_no_web_navigation_in_chunks():
    hits = [(c["doc_id"], k) for c in CHUNKS for k in NAV if k in c["text"]]
    assert hits == []


def test_only_official_full_texts():
    docs = {c["doc_id"].split("#")[0] for c in CHUNKS}
    assert not any("excerpt" in d for d in docs)
    assert {"es_lpi_full", "berne_full", "us_usc_17_106", "us_usc_17_201", "us_usc_17_302"} <= docs


def test_every_chunk_has_label_link_and_unique_id():
    ids = [c["doc_id"] for c in CHUNKS]
    assert len(ids) == len(set(ids))
    for c in CHUNKS:
        assert c["ref_label"] and c["ref_url"], c["doc_id"]


def test_article_chunk_points_to_its_lines_and_anchor():
    c = next(c for c in CHUNKS if c["doc_id"] == "es_lpi_full#art43")
    assert c["ref_url"].endswith("#a43")
    assert c["text"].startswith("Artículo 43. Transmisión")
    raw = (ROOT / "data" / "corpus" / "es_lpi_full.txt").read_text(encoding="utf-8").splitlines()
    assert raw[c["line_start"] - 1].startswith("Artículo 43.")


def test_bm25_finds_the_right_article():
    pol = load_policy()
    top = lambda q, j: source_required_answer(q, j, pol)["citations"][0]["meta"]["ref_label"]
    assert top("derechos morales irrenunciables paternidad integridad", "ES") == "LPI art. 14"
    assert top("plazo de la cesión cinco años ámbito territorial", "ES") == "LPI art. 43"
    assert top("moral rights author claim authorship", "INT") == "Berna art. 6bis"
    assert top("derecho de reproducción", "EU") == "InfoSoc art. 2"
    assert top("transfer of ownership written instrument", "US").startswith("17 USC §201")


def test_bm25_ignores_accents_and_plurals():
    a = [c["meta"]["doc_id"] for c in retrieve_candidates("cesion obras futuras", k=3)]
    b = [c["meta"]["doc_id"] for c in retrieve_candidates("cesiones de la obra futura", k=3)]
    assert a[0] == b[0]


def test_reference_lookup_handles_bis_and_subsections():
    assert retrieve_by_reference("LPI art. 48 bis")[0]["meta"]["doc_id"] == "es_lpi_full#art48-bis"
    assert retrieve_by_reference("17 USC §201")[0]["meta"]["ref_label"].startswith("17 USC §201")
