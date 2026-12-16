"""Descomposición de una cláusula en preguntas jurídicas (Inquiry Graph).

Cada nodo nace de algo que hay (o que falta) en la cláusula, y declara en
'encaje_ref' el artículo que lo gobierna en la jurisdicción elegida. Ese
encaje es el que luego se recupera y se comprueba (EEE.J).
"""
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional
import re


@dataclass
class InquiryNode:
    pregunta: str
    encaje_ref: str  # e.g., 'LPI art. 14'; vacío si el corpus no cubre la cuestión
    principio: str   # e.g., 'favor auctoris'
    evidencias_requeridas: List[str]
    alternativa: str
    motivo: str = ""  # por qué se formula esta pregunta para esta cláusula
    issue: str = ""


# Encaje por jurisdicción. "" = el corpus actual no tiene la norma aplicable,
# y la pregunta se plantea igualmente (sin ancla, no suma ni resta en EEE.J).
_ENCAJE = {
    "alcance": {"ES": "LPI art. 17-21; LPI art. 43", "EU": "InfoSoc art. 2-4",
                "US": "17 USC §106; 17 USC §201", "INT": "Berna art. 8-12"},
    "morales": {"ES": "LPI art. 14; Berna art. 6bis", "EU": "Berna art. 6bis",
                "US": "Berna art. 6bis", "INT": "Berna art. 6bis"},
    "temporalidad": {"ES": "LPI art. 43; LPI art. 26", "EU": "",
                     "US": "17 USC §302", "INT": "Berna art. 7"},
    "territorialidad": {"ES": "LPI art. 43", "EU": "", "US": "", "INT": "Berna art. 5"},
    "modalidades": {"ES": "LPI art. 43", "EU": "", "US": "", "INT": ""},
    "obras_futuras": {"ES": "LPI art. 43", "EU": "", "US": "", "INT": ""},
    "exclusividad": {"ES": "LPI art. 48; LPI art. 50", "EU": "", "US": "17 USC §201", "INT": ""},
}

_PLANTILLAS = {
    "alcance": dict(
        pregunta="¿Qué derechos de explotación se transmiten y con qué alcance?",
        principio="seguridad jurídica",
        evidencias_requeridas=["Derechos cedidos enumerados", "Artículos que los definen"],
        alternativa="Enumerar los derechos cedidos (reproducción, distribución, comunicación pública, transformación)"),
    "morales": dict(
        pregunta="¿Se respetan los derechos morales (paternidad e integridad)?",
        principio="favor auctoris",
        evidencias_requeridas=["Referencia expresa a paternidad e integridad"],
        alternativa="Prever autorización previa y por escrito para modificaciones sustanciales"),
    "temporalidad": dict(
        pregunta="¿Está fijado el plazo de la cesión y es compatible con la duración legal?",
        principio="proporcionalidad",
        evidencias_requeridas=["Plazo pactado", "Regla supletoria o duración legal"],
        alternativa="Fijar un plazo determinado con renovación expresa"),
    "territorialidad": dict(
        pregunta="¿Está delimitado el ámbito territorial?",
        principio="seguridad jurídica",
        evidencias_requeridas=["Territorio pactado", "Regla supletoria"],
        alternativa="Enumerar los países en un anexo"),
    "modalidades": dict(
        pregunta="¿Están determinadas las modalidades de explotación?",
        principio="interpretación restrictiva de la cesión",
        evidencias_requeridas=["Modalidades enumeradas"],
        alternativa="Limitar a las modalidades enumeradas en un anexo"),
    "obras_futuras": dict(
        pregunta="¿Se ceden obras futuras indeterminadas?",
        principio="favor auctoris",
        evidencias_requeridas=["Identificación de las obras cedidas"],
        alternativa="Limitar la cesión a obras identificadas"),
    "exclusividad": dict(
        pregunta="¿La cesión es exclusiva y está pactada de forma expresa?",
        principio="seguridad jurídica",
        evidencias_requeridas=["Mención expresa de la exclusiva"],
        alternativa="Indicar expresamente si la cesión es exclusiva o no exclusiva"),
}

# Señales en el texto que hacen pertinente cada pregunta.
_SENALES = {
    "morales": r"moral|paternidad|integridad|modific|adapta|waive",
    "temporalidad": r"plazo|duraci[oó]n|años?\b|perpetu|indefinid|\bterm\b|years?\b",
    "territorialidad": r"territor|pa[ií]s|mundo|mundial|worldwide|world",
    "modalidades": r"soporte|modalidad|medio|formato|media\b",
    "obras_futuras": r"futur",
    "exclusividad": r"exclusiv",
}

# Flags del detector que obligan a formular la pregunta correspondiente.
_FLAG_NODO = {
    "renuncia moral general": "morales",
    "territorialidad ambigua": "territorialidad",
    "modalidades genéricas": "modalidades",
    "cesión futura genérica": "obras_futuras",
}


_AMBITO = re.compile(
    r"\bced[eiao]|cesi[oó]n|licen[cs]|autoriz|transmi|explotaci|derechos? de autor|"
    r"propiedad intelectual|derechos? morales?|copyright|moral rights|\bgrants?\b|\bassign|"
    r"\btransfer|\brights?\b|royalt",
    re.IGNORECASE,
)


def in_scope(clause: str) -> bool:
    """¿La cláusula cede, licencia o regula derechos de propiedad intelectual?
    Si no, el análisis queda fuera del ámbito de la herramienta."""
    return bool(_AMBITO.search(clause or ""))


def _flags(clause: str, jurisdiction: str) -> List[str]:
    try:
        from lex_domus.flagger import detect_flags
        return detect_flags(clause, jurisdiction)
    except Exception:
        return []


def decompose_clause(clause: str, jurisdiction: str, flags: Optional[List[str]] = None) -> List[Dict]:
    txt = (clause or "").lower()
    jur = jurisdiction if jurisdiction in ("ES", "EU", "US", "INT") else "ES"
    flags = _flags(clause, jur) if flags is None else flags

    elegidos: Dict[str, str] = {"alcance": "siempre: objeto de la cesión"}
    for flag in flags:
        nodo = _FLAG_NODO.get(flag)
        if nodo:
            elegidos.setdefault(nodo, f"riesgo detectado: {flag}")
    for nodo, rx in _SENALES.items():
        if re.search(rx, txt):
            elegidos.setdefault(nodo, "la cláusula lo menciona")
    if jur == "ES":
        # Si faltan plazo o territorio, el art. 43.2 LPI aplica reglas supletorias.
        elegidos.setdefault("temporalidad", "la cláusula no fija plazo (LPI art. 43.2)")
        elegidos.setdefault("territorialidad", "la cláusula no fija territorio (LPI art. 43.2)")

    orden = ["alcance", "morales", "temporalidad", "territorialidad",
             "modalidades", "obras_futuras", "exclusividad"]
    nodes = []
    for nodo in orden:
        if nodo in elegidos:
            nodes.append(InquiryNode(issue=nodo, encaje_ref=_ENCAJE[nodo][jur], motivo=elegidos[nodo],
                                     **_PLANTILLAS[nodo]))
    return [asdict(n) for n in nodes]
