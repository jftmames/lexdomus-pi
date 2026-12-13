from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import json, re

from lex_domus.text import tokenize

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data" / "docs_chunks" / "chunks.jsonl"

_WORD = re.compile(r"\w+", re.U)

# Campos de cada chunk que forman sus metadatos (todo menos el texto).
_META_FIELDS = (
    "doc_id", "source", "jurisdiction", "title", "family", "ref_label", "heading",
    "ref_url", "pinpoint", "line_start", "line_end", "notas",
)

# Prefijo de la referencia (en encaje_ref / ref_label) -> familia del corpus
_FAMILY_BY_PREFIX = {
    "LPI": "LPI",
    "BERNA": "BERNE",
    "INFOSOC": "INFOSOC",
    "17 USC": "USC17",
}

_REF_RX = re.compile(
    r"(LPI|Berna|InfoSoc|17\s*USC)\s*(?:art\.|§)\s*(\d+(?:\s?(?:bis|ter|quater))?)(?:\s*-\s*(\d+))?",
    re.IGNORECASE,
)


def _tok(s: str) -> set:
    return set(_WORD.findall((s or "").lower()))


def _score(query_tokens: set, text: str) -> int:
    if not text:
        return 0
    return len(query_tokens & _tok(text))


def _meta(rec: Dict[str, Any]) -> Dict[str, Any]:
    """Metadatos del chunk. El ingest los guarda en el nivel superior del
    registro (no bajo 'meta'); se aceptan ambos formatos."""
    nested = rec.get("meta")
    if isinstance(nested, dict) and nested:
        return dict(nested)
    return {k: rec[k] for k in _META_FIELDS if k in rec}


_CACHE: Dict[str, Any] = {"mtime": None, "chunks": [], "bm25": None}


def _load_chunks() -> List[Dict[str, Any]]:
    """Lee chunks.jsonl una vez y lo reutiliza mientras el fichero no cambie."""
    if not CHUNKS.exists():
        return []
    mtime = CHUNKS.stat().st_mtime
    if _CACHE["mtime"] == mtime:
        return _CACHE["chunks"]
    out = []
    with CHUNKS.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    _CACHE["mtime"], _CACHE["chunks"], _CACHE["bm25"] = mtime, out, None
    return out


def _bm25():
    """Índice BM25 sobre encabezado + texto de cada fragmento. Se construye en
    memoria a partir de chunks.jsonl (unos milisegundos) y se reutiliza."""
    chunks = _load_chunks()
    if _CACHE["bm25"] is None and chunks:
        docs = [tokenize(f"{c.get('heading', '')} {c.get('text', '')}") for c in chunks]
        try:
            from rank_bm25 import BM25Okapi
            _CACHE["bm25"] = BM25Okapi(docs)
        except Exception:
            _CACHE["bm25"] = ("overlap", [set(d) for d in docs])
    return _CACHE["bm25"]


def retrieve_candidates(query: str, k: int = 6) -> List[Dict[str, Any]]:
    """
    Búsqueda BM25 (rank_bm25) sobre los fragmentos del corpus. Si rank_bm25 no
    está instalado, puntúa por términos en común. Devuelve {'text', 'meta'}.
    """
    q = tokenize(query)
    chunks = _load_chunks()
    if not q or not chunks:
        return []
    index = _bm25()
    if isinstance(index, tuple):
        qs = set(q)
        scores = [float(len(qs & d)) for d in index[1]]
    else:
        scores = list(index.get_scores(q))
    order = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)
    out = []
    for i in order[:k]:
        if scores[i] <= 0:
            break
        rec = chunks[i]
        out.append({"text": rec.get("text", ""), "meta": _meta(rec), "score": round(float(scores[i]), 3)})
    return out


# ---------------------------------------------------------------------------
# Recuperación anclada: trae el artículo que cada pregunta declara relevante
# (campo encaje_ref del nodo, p. ej. "LPI art. 14; Berna art. 6bis").
# ---------------------------------------------------------------------------

def parse_refs(refs: str) -> List[Tuple[str, str]]:
    """'LPI art. 17-19; Berna art. 6bis' -> [('LPI','17'),('LPI','18'),('LPI','19'),('BERNE','6bis')]"""
    out: List[Tuple[str, str]] = []
    for m in _REF_RX.finditer(refs or ""):
        prefix = re.sub(r"\s+", " ", m.group(1).upper())
        family = _FAMILY_BY_PREFIX.get(prefix)
        if not family:
            continue
        start, end = m.group(2), m.group(3)
        if end and start.isdigit():
            out.extend((family, str(n)) for n in range(int(start), int(end) + 1))
        else:
            out.append((family, re.sub(r"\s+", "", start).lower()))
    return out


def _heading_rx(family: str, art: str) -> Optional[re.Pattern]:
    a = re.escape(art)
    if family == "LPI":
        m = re.fullmatch(r"(\d+)(bis|ter|quater|quinquies|sexies|septies)?", art)
        if not m:
            return None
        suf = f" {m.group(2)}" if m.group(2) else ""
        return re.compile(rf"(?m)^Artículo {m.group(1)}{suf}\.")  # "Artículo 14. Contenido..."
    if family == "INFOSOC":
        return re.compile(rf"(?m)^Artículo {a}\s*$")        # título en línea propia
    if family == "BERNE":
        # Texto OMPI en inglés: "Article 6" y, en la línea siguiente, "bis".
        m = re.fullmatch(r"(\d+)(bis|ter)?", art)
        if not m:
            return None
        num, suffix = m.group(1), m.group(2)
        if suffix:
            return re.compile(rf"(?m)^(?:Artículo|Article) {num}\s*(?:\n\s*)?{suffix}\b")
        return re.compile(rf"(?m)^(?:Artículo|Article) {num}\s*$(?!\n\s*(?:bis|ter)\b)")
    if family == "USC17":
        return re.compile(rf"§\s*{a}\b")
    return None


def _label(family: str, art: str) -> str:
    if family == "LPI":
        art = re.sub(r"^(\d+)(bis|ter|quater|quinquies|sexies|septies)$", r"\1 \2", art)
    return {
        "LPI": f"LPI art. {art}",
        "BERNE": f"Berna art. {art}",
        "INFOSOC": f"InfoSoc art. {art}",
        "USC17": f"17 USC §{art}",
    }.get(family, "")


def _norm(label: str) -> str:
    return re.sub(r"\s+", "", label or "").lower()


def _match_strength(citation: Dict[str, Any], family: str, art: str) -> int:
    """2 = el texto contiene el encabezado del artículo; 1 = solo la etiqueta
    del chunk lo nombra (el ingest etiqueta por la primera mención, que a
    veces es una remisión); 0 = no lo contiene."""
    meta = citation.get("meta", {}) or {}
    if meta.get("family") and meta.get("family") != family:
        return 0
    rx = _heading_rx(family, art)
    if rx and rx.search(citation.get("text", "") or ""):
        return 2
    label = _norm(meta.get("ref_label", ""))
    target = _norm(_label(family, art))
    if label == target or label.startswith(target + "("):  # 17 USC §201(d) es §201
        return 1
    return 0


def matches_reference(citation: Dict[str, Any], refs: str) -> bool:
    """¿La cita contiene alguno de los artículos de 'refs'?"""
    return any(_match_strength(citation, f, a) > 0 for f, a in parse_refs(refs))


def _doc_rank(c: Dict[str, Any]) -> int:
    # Texto oficial completo antes que versiones parciales o resúmenes.
    doc = str(c["meta"].get("doc_id", ""))
    if "_full#" in doc:
        return 0
    if "_excerpt#" in doc:
        return 2
    return 1


def retrieve_by_reference(refs: str, k: int = 3) -> List[Dict[str, Any]]:
    """Mejor chunk para cada artículo citado en 'refs' (uno por artículo,
    en el orden en que se citan), hasta k."""
    wanted = parse_refs(refs)
    if not wanted:
        return []
    chunks = [{"text": r.get("text", ""), "meta": _meta(r)} for r in _load_chunks()]
    out: List[Dict[str, Any]] = []
    seen = set()
    for family, art in wanted:
        best = None
        best_key = None
        for c in chunks:
            s = _match_strength(c, family, art)
            if s == 0:
                continue
            key = (-s, _doc_rank(c))
            if best is None or key < best_key:
                best, best_key = c, key
        if best is not None:
            doc = best["meta"].get("doc_id")
            if doc not in seen:
                seen.add(doc)
                # 'anchor' = artículo por el que se trajo la cita. Puede no
                # coincidir con ref_label, que el ingest asigna por la primera
                # mención de un artículo dentro del chunk.
                out.append({"text": best["text"],
                            "meta": {**best["meta"], "anchor": _label(family, art)}})
        if len(out) >= k:
            break
    return out
