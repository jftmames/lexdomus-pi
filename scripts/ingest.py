"""Corpus oficial -> data/docs_chunks/chunks.jsonl

Un fragmento por artículo (o por parte de un artículo largo), con su etiqueta,
su enlace y las líneas del fichero de origen. Se descartan los menús y avisos
de las webs de origen, los extractos redactados a mano y los duplicados.
"""
import json, re, pathlib
from typing import List, Dict, Tuple, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORPUS_DIR = ROOT / "data" / "corpus"
CHUNKS_DIR = ROOT / "data" / "docs_chunks"
CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

MAX_CHARS = 1200

# Ficheros que forman el corpus. Por familia, el primero que exista y tenga
# contenido. El resto (extractos *_excerpt, es_lpi.txt, berne.txt,
# us_usc_17.txt) son resúmenes, páginas equivocadas o duplicados.
CANONICAL = [
    ("LPI", ["es_lpi_full.txt"]),
    ("INFOSOC", ["eu_infosoc_full.txt", "eu_infosoc.txt"]),
    ("BERNE", ["berne_full.txt"]),
    ("USC17", ["us_usc_17_106.txt"]),
    ("USC17", ["us_usc_17_201.txt"]),
    ("USC17", ["us_usc_17_302.txt"]),
]

META = {
    "LPI": {"source": "BOE", "jurisdiction": "ES", "title": "Ley de Propiedad Intelectual (España)",
            "url": "https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930"},
    "INFOSOC": {"source": "EUR-Lex", "jurisdiction": "EU", "title": "Directiva 2001/29/CE (InfoSoc)",
                "url": "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX%3A32001L0029"},
    "BERNE": {"source": "WIPO/OMPI", "jurisdiction": "INT", "title": "Convenio de Berna",
              "url": "https://www.wipo.int/wipolex/es/text/283698"},
    "USC17": {"source": "USC (Cornell/LII)", "jurisdiction": "US", "title": "17 U.S.C.",
              "url": "https://www.law.cornell.edu/uscode/text/17"},
}

Line = Tuple[int, str]  # (número de línea en el fichero, texto)


def read_lines(path: pathlib.Path) -> List[Line]:
    raw = re.sub(r"\r\n?", "\n", path.read_text(encoding="utf-8"))
    return [(i + 1, ln.strip()) for i, ln in enumerate(raw.split("\n")) if ln.strip()]


def new_segment(label: str, heading: str, url: str, pinpoint: bool = True, head_n: int = 0) -> Dict:
    # head_n: cuántas líneas iniciales son encabezado (no se funden con el texto)
    return {"label": label, "heading": heading, "url": url, "pinpoint": pinpoint,
            "head_n": head_n, "lines": [], "notas": []}


# --------------------------------------------------------------------------
# LPI (BOE, texto consolidado)
# --------------------------------------------------------------------------
LPI_ART = re.compile(r"^Artículo (\d+)(?: (bis|ter|quater|quinquies|sexies|septies))?\.\s+(.*)$")
LPI_DISP = re.compile(r"^Disposición (adicional|transitoria|derogatoria|final) ([^.]+)\.\s*(.*)$")
LPI_BLOQUE = re.compile(r"^\[Bloque \d+: #([\w-]+)\]$")
LPI_DROP = re.compile(
    r"^(Subir|Seleccionar redacción:?|Texto original, publicado.*|Última actualización, publicada.*|"
    r"Modificación publicada.*|Texto añadido, publicado.*|Redacción anterior.*|"
    r"(LIBRO|TÍTULO|CAPÍTULO|Sección)\s+\S+.*)$")
LPI_NOTA = re.compile(r"^(Se (modifica|añade|suprime|deroga|da nueva redacción)|Téngase en cuenta|Ref\. BOE-|"
                      r"Su anterior numeración)")
LPI_END = re.compile(r"^Este documento es de carácter informativo")


def parse_lpi(lines: List[Line]) -> List[Dict]:
    base = META["LPI"]["url"]
    segs, cur, anchor = [], None, None
    started = False
    for n, t in lines:
        if LPI_END.match(t):
            break
        m_b = LPI_BLOQUE.match(t)
        if m_b:
            anchor = m_b.group(1)
            continue
        m_a, m_d = LPI_ART.match(t), LPI_DISP.match(t)
        if m_a or (started and m_d) or (started and t == "ANEXO"):
            started = True
            if m_a:
                num = m_a.group(1) + (f" {m_a.group(2)}" if m_a.group(2) else "")
                label = f"LPI art. {num}"
            elif m_d:
                label = f"LPI disp. {m_d.group(1)} {m_d.group(2)}"
            else:
                label = "LPI anexo"
            cur = new_segment(label, t, f"{base}#{anchor}" if anchor else base, head_n=1)
            anchor = None
            segs.append(cur)
            cur["lines"].append((n, t))
            continue
        if not started or cur is None or LPI_DROP.match(t):
            continue
        if LPI_NOTA.match(t):
            cur["notas"].append(t)
            continue
        cur["lines"].append((n, t))
    return segs


# --------------------------------------------------------------------------
# Directiva InfoSoc (EUR-Lex)
# --------------------------------------------------------------------------
EU_ART = re.compile(r"^Artículo (\d+)$")
EU_CDO = re.compile(r"^\((\d+)\)\s+\S")


def parse_infosoc(lines: List[Line]) -> List[Dict]:
    base = META["INFOSOC"]["url"]
    segs, cur, zone = [], None, None
    for n, t in lines:
        if t.startswith("Considerando lo siguiente"):
            zone = "cdo"
            continue
        if t.startswith("HAN ADOPTADO LA PRESENTE DIRECTIVA"):
            zone, cur = "art", None
            continue
        if t.startswith("Hecho en Bruselas"):
            break
        if zone == "cdo":
            m = EU_CDO.match(t)
            if m:
                cur = new_segment(f"InfoSoc cdo. {m.group(1)}", f"Considerando ({m.group(1)})", base)
                segs.append(cur)
            if cur is not None:
                cur["lines"].append((n, t))
        elif zone == "art":
            m = EU_ART.match(t)
            if m:
                cur = new_segment(f"InfoSoc art. {m.group(1)}", t, base, head_n=2)
                segs.append(cur)
                cur["lines"].append((n, t))
                continue
            if cur is None or t.startswith("CAPÍTULO"):
                continue
            if len(cur["lines"]) == 1:
                cur["heading"] = f"{cur['heading']}. {t}"  # título del artículo
            cur["lines"].append((n, t))
    return segs


# --------------------------------------------------------------------------
# Convenio de Berna (texto auténtico en inglés de WIPO Lex)
# --------------------------------------------------------------------------
BERNE_ART = re.compile(r"^Article (\d+|[IVX]+)$")
BERNE_END = re.compile(r"^This Table of Contents is added")


def parse_berne(lines: List[Line]) -> List[Dict]:
    base = META["BERNE"]["url"]
    segs, cur = [], None
    i = 0
    while i < len(lines):
        n, t = lines[i]
        if BERNE_END.match(t):
            if cur and cur["lines"] and re.fullmatch(r"\d{1,2}", cur["lines"][-1][1]):
                cur["lines"].pop()  # marca de la nota al pie
            break
        m = BERNE_ART.match(t)
        if m:
            j, suf = i + 1, ""
            if j < len(lines) and lines[j][1] in ("bis", "ter", "quater"):
                suf, j = lines[j][1], j + 1
            title = lines[j][1] if j < len(lines) else ""
            # Un encabezado va seguido de su título; una remisión ("Article II, refer to…"), no.
            if title[:1].isupper() and not title.startswith("Article"):
                num = m.group(1) + suf
                label = f"Berna art. {num}" if m.group(1).isdigit() else f"Berna anexo art. {num}"
                cur = new_segment(label, f"Article {num}. {title}", base, head_n=2)
                segs.append(cur)
                cur["lines"].extend([(n, f"Article {num}"), (lines[j][0], title)])
                i = j + 1
                continue
        if cur is not None and not re.fullmatch(r"\d{1,2}", t):  # notas al pie sueltas
            cur["lines"].append((n, t))
        i += 1
    return segs


# --------------------------------------------------------------------------
# 17 U.S.C. (Cornell LII, una sección por fichero)
# --------------------------------------------------------------------------
USC_SUB = re.compile(r"^\(([a-z])\)$")


def parse_usc(lines: List[Line], sec: str) -> List[Dict]:
    url = f"https://www.law.cornell.edu/uscode/text/17/{sec}"
    texts = [t for _, t in lines]
    try:
        start = next(k for k, t in enumerate(texts) if t == "next") + 1
    except StopIteration:
        return []
    end_notes = next((k for k, t in enumerate(texts) if t.startswith("U.S. Code Toolbox")), len(texts))
    # El texto legal termina donde empieza la referencia de origen "(Pub. L. …".
    credit = next((k for k in range(start, end_notes)
                   if (texts[k] == "(" and k + 1 < end_notes and texts[k + 1].startswith("Pub. L."))
                   or texts[k].startswith("(Pub. L.")), end_notes)

    heading = next((t for t in texts if re.match(rf"^17 U\.S\. Code § {sec} - ", t) and "|" not in t),
                   f"17 U.S. Code § {sec}")
    segs: List[Dict] = []
    cur = new_segment(f"17 USC §{sec}", heading, url)
    segs.append(cur)
    for k in range(start, credit):
        n, t = lines[k]
        m = USC_SUB.match(t)
        if m:
            cur = new_segment(f"17 USC §{sec}({m.group(1)})", cur["heading"], url)
            segs.append(cur)
        cur["lines"].append((n, t))
    segs = [s for s in segs if s["lines"]]
    notes = new_segment(f"17 USC §{sec} (notas)", f"{heading} (notas)", url, pinpoint=False)
    notes["lines"] = lines[credit:end_notes]
    if notes["lines"]:
        segs.append(notes)
    return segs


# --------------------------------------------------------------------------
# Párrafos y fragmentos
# --------------------------------------------------------------------------
PARA_START = re.compile(r"^(\(\w{1,4}\)(\s|$)|\d+\.º?\s|[a-z]\)\s)")


def paragraphs(lines: List[Line], head_n: int = 0) -> List[Tuple[int, int, str]]:
    """Recompone en párrafos las líneas que la web de origen partió (remisiones,
    comas, fechas sueltas). Solo cambia espacios, no palabras."""
    out: List[List] = []
    for idx, (n, t) in enumerate(lines):
        if (out and idx > head_n and not PARA_START.match(t)
                and not re.search(r"[.:;]$", out[-1][2])):
            out[-1][1] = n
            out[-1][2] = f"{out[-1][2]} {t}"
        else:
            out.append([n, n, t])
    tidy = []
    for a, b, t in out:
        t = re.sub(r"\s+([,.;:)])", r"\1", t)
        t = re.sub(r"\(\s+", "(", t)
        tidy.append((a, b, t))
    return tidy


def chunks_of(seg: Dict) -> List[Tuple[int, int, str]]:
    paras = paragraphs(seg["lines"], seg.get("head_n", 0))
    out, buf = [], []
    for p in paras:
        if buf and sum(len(x[2]) + 1 for x in buf) + len(p[2]) > MAX_CHARS:
            out.append(buf)
            buf = []
        buf.append(p)
    if buf:
        out.append(buf)
    return [(b[0][0], b[-1][1], "\n".join(x[2] for x in b)) for b in out]


def slug(label: str) -> str:
    s = label.lower()
    for a, b in (("lpi ", ""), ("infosoc ", ""), ("berna ", ""), ("17 usc §", "sec"), ("art. ", "art"),
                 ("cdo. ", "cdo"), ("disp. ", "disp-"), (" (notas)", "-notas")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def pick(names: List[str]) -> Optional[pathlib.Path]:
    for name in names:
        p = CORPUS_DIR / name
        if p.exists() and p.stat().st_size > 1000:
            return p
    return None


def main():
    out_path = CHUNKS_DIR / "chunks.jsonl"
    total = 0
    with open(out_path, "w", encoding="utf-8") as out:
        for family, names in CANONICAL:
            path = pick(names)
            if path is None:
                print(f"[ingest] AVISO: sin texto para {family} ({', '.join(names)})")
                continue
            lines = read_lines(path)
            if family == "LPI":
                segs = parse_lpi(lines)
            elif family == "INFOSOC":
                segs = parse_infosoc(lines)
            elif family == "BERNE":
                segs = parse_berne(lines)
            else:
                segs = parse_usc(lines, path.stem.rsplit("_", 1)[-1])
            meta = META[family]
            n_file = 0
            for seg in segs:
                for k, (l0, l1, text) in enumerate(chunks_of(seg)):
                    record = {
                        "doc_id": f"{path.stem}#{slug(seg['label'])}" + (f"-{k + 1}" if k else ""),
                        "source": meta["source"],
                        "jurisdiction": meta["jurisdiction"],
                        "title": meta["title"],
                        "family": family,
                        "ref_label": seg["label"],
                        "heading": seg["heading"],
                        "ref_url": seg["url"],
                        "pinpoint": seg["pinpoint"],
                        "line_start": l0,
                        "line_end": l1,
                        "text": text,
                    }
                    if seg["notas"]:
                        record["notas"] = seg["notas"]
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    n_file += 1
            print(f"[ingest] {path.name}: {len(segs)} segmentos, {n_file} fragmentos")
            total += n_file
    print(f"[ingest] {total} fragmentos -> {out_path}")


if __name__ == "__main__":
    main()
