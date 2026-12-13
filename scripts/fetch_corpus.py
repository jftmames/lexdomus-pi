import re, requests, pathlib
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "corpus"
OUT.mkdir(parents=True, exist_ok=True)

MIN_CHARS = 5000

SOURCES = [
    # LPI (BOE consolidado)
    ("es_lpi_full.txt", "https://www.boe.es/buscar/act.php?id=BOE-A-1996-8930"),
    # InfoSoc
    ("eu_infosoc_full.txt", "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX%3A32001L0029"),
    # Berna (WIPO - texto consolidado)
    ("berne_full.txt", "https://www.wipo.int/wipolex/es/text/283698"),
    # 17 USC sections (Cornell LII)
    ("us_usc_17_106.txt", "https://www.law.cornell.edu/uscode/text/17/106"),
    ("us_usc_17_201.txt", "https://www.law.cornell.edu/uscode/text/17/201"),
    ("us_usc_17_302.txt", "https://www.law.cornell.edu/uscode/text/17/302"),
]

def clean_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    # elimina scripts/estilos
    for bad in soup(["script","style","nav","header","footer"]):
        bad.decompose()
    text = soup.get_text("\n", strip=True)
    # normaliza espacios y saltos
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text

def fetch_one(name: str, url: str):
    print(f"[fetch] {name} <- {url}")
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "LexDomus-PI corpus fetcher"})
        r.raise_for_status()
        txt = clean_text(r.text)
        # Algunas webs devuelven una página de verificación sin el texto legal:
        # en ese caso se conserva la copia anterior en lugar de sustituirla por nada.
        if len(txt) < MIN_CHARS:
            print(f"[fetch] WARN: {url} devolvió {len(txt)} caracteres; se conserva la copia anterior")
            return
        (OUT / name).write_text(txt, encoding="utf-8")
        print(f"[fetch] OK -> {OUT/name}")
    except Exception as e:
        print(f"[fetch] WARN: no se pudo descargar {url} ({type(e).__name__})")

def main():
    for name, url in SOURCES:
        fetch_one(name, url)
    # Los extractos *_excerpt ya no se generan: eran resúmenes, no texto oficial,
    # y scripts/ingest.py solo indexa el texto completo de cada norma.
    print("[fetch] done")

if __name__ == "__main__":
    main()
