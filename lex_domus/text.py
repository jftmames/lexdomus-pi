"""Normalización de texto común al índice BM25 y a las consultas."""
import re
import unicodedata
from typing import List

_WORD = re.compile(r"[a-z0-9]+")

STOPWORDS = set("""
a al algo algun alguna algunas alguno algunos ante antes aquel aquella aquellas aquellos aqui asi
cada como con contra cual cuales cualquier cuando de del desde donde dos e el ella ellas ello ellos
en entre era es esa esas ese eso esos esta estas este esto estos fue fueron ha han hasta hay la las
le les lo los mas me mi mis mismo muy na ni no nos o otra otras otro otros para pero poco por porque
que quien se ser si sin sino sobre su sus tal tambien tan te tiene tienen todo todos tu un una unas
uno unos y ya
about above after all also an and any are as at be been before being between both but by can could
did do does for from had has have he her his how if in into is it its may more most must no not of
on or other our shall should so such than that the their them then there these they this those to
under upon was were what when where which who will with would
""".split())


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _stem(tok: str) -> str:
    # Raíz ligera: quita plurales y recorta. Suficiente para "derecho/derechos",
    # "moral/morales", "cesión/cesiones", "license/licenses".
    if len(tok) > 4:
        for suf in ("es", "s"):
            if tok.endswith(suf):
                tok = tok[: -len(suf)]
                break
    return tok[:6]


def tokenize(text: str) -> List[str]:
    t = strip_accents((text or "").lower())
    return [_stem(w) for w in _WORD.findall(t) if w not in STOPWORDS and len(w) > 1]
