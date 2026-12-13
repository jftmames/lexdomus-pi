import re
from typing import List, Dict, Optional

PATTERNS = {
    "renuncia moral general": [
        r"renunci[ae]\s+a\s+todos?\s+sus\s+derechos\s+morales",
        r"waiv(e|er).*(moral rights)"
    ],
    "territorialidad ambigua": [
        r"\bworldwide\b",
        r"duración máxima permitida en cualquier país",
        r"en\s+cualquier\s+país"
    ],
    "modalidades genéricas": [
        r"cualquier\s+soporte\s+conocido\s+o\s+por\s+conocerse",
        r"any\s+media\s+now\s+known\s+or\s+hereafter\s+devised"
    ],
    "cesión futura genérica": [
        r"obras?\s+futuras?\s+del\s+autor",
        r"future\s+works"
    ]
}

def detect_flags(clause: str, jurisdiction: str) -> List[str]:
    txt = clause.lower()
    found = []
    for flag, regexes in PATTERNS.items():
        for rx in regexes:
            if re.search(rx, txt, re.IGNORECASE):
                found.append(flag)
                break
    # Reglas simples por jurisdicción (ejemplo)
    if jurisdiction == "ES" and "renuncia" in txt and "morales" in txt:
        if "parcial" not in txt and "limitada" not in txt:
            if "renuncia moral general" not in found:
                found.append("renuncia moral general")
    return sorted(set(found))

# Remedio por riesgo detectado. "ES" cita la LPI; "default" vale para el resto.
REMEDIES: Dict[str, Dict[str, str]] = {
    "renuncia moral general": {
        "ES": ("El Autor conserva sus derechos morales, que son irrenunciables e inalienables "
               "(LPI art. 14). Toda modificación sustancial de la Obra requerirá su autorización "
               "previa y por escrito, y se mencionará siempre su autoría."),
        "EU": ("El Autor conserva los derechos de paternidad e integridad sobre la Obra "
               "(Berna art. 6bis). Toda modificación sustancial requerirá su autorización previa y por escrito."),
        "INT": ("El Autor conserva los derechos de paternidad e integridad sobre la Obra "
                "(Berna art. 6bis). Toda modificación sustancial requerirá su autorización previa y por escrito."),
        "default": ("No se incluye una renuncia general a derechos morales: cualquier renuncia "
                    "se limitará a los usos enumerados en el Anexo I."),
    },
    "territorialidad ambigua": {
        "ES": ("La cesión se limita a los países enumerados en el Anexo II; a falta de mención, "
               "quedaría limitada al país en que se realiza la cesión (LPI art. 43.2)."),
        "default": "La cesión se limita a los países enumerados en el Anexo II.",
    },
    "modalidades genéricas": {
        "ES": ("La cesión comprende únicamente las modalidades de explotación enumeradas en el "
               "Anexo I y no alcanza a modalidades inexistentes o desconocidas en el momento de "
               "la cesión (LPI art. 43.5)."),
        "default": ("La cesión comprende únicamente las modalidades de explotación enumeradas en el "
                    "Anexo I; los nuevos medios requerirán un acuerdo adicional."),
    },
    "cesión futura genérica": {
        "ES": ("La cesión se limita a la Obra identificada en el Anexo I y no comprende el "
               "conjunto de obras futuras del Autor (LPI art. 43.3)."),
        "default": ("La cesión se limita a la Obra identificada en el Anexo I; cada obra futura "
                    "requerirá un acuerdo específico."),
    },
}

_TERRITORIO = {"ES": "España", "EU": "los Estados miembros de la UE", "US": "Estados Unidos"}


def _remedy(flag: str, jurisdiction: str) -> str:
    r = REMEDIES.get(flag, {})
    return r.get(jurisdiction) or r.get("default", "")


def propose_alternative(clause: str, jurisdiction: str, flags: Optional[List[str]] = None) -> str:
    """Redacción alternativa construida a partir de los riesgos detectados.
    Los corchetes marcan lo que deben decidir y completar las partes."""
    flags = detect_flags(clause, jurisdiction) if flags is None else flags
    if "territorialidad ambigua" in flags:
        territorio = ""  # lo fija el remedio específico, más abajo
    elif jurisdiction in _TERRITORIO:
        territorio = f", para el territorio de {_TERRITORIO[jurisdiction]}"
    else:
        territorio = ", para los países enumerados en el Anexo II"
    base = (
        "El Titular cede a la Entidad, con carácter [exclusivo / no exclusivo], los derechos de "
        "[reproducción / distribución / comunicación pública / transformación] sobre la Obra "
        f"identificada en el Anexo I{territorio}, por un plazo de [N] años."
    )
    remedios = [_remedy(f, jurisdiction) for f in flags if f in REMEDIES]
    cierre = "Los términos entre corchetes deben decidirlos y completarlos las partes."
    return " ".join([base, *remedios, cierre])


def addressed_flags(flags: List[str], alternative: str) -> List[str]:
    """Flags cuyo remedio aparece en la alternativa (para EEE.P)."""
    alt = alternative or ""
    return [f for f in flags if any(t and t in alt for t in REMEDIES.get(f, {}).values())]
