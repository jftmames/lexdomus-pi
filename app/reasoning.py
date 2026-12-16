"""Líneas de deliberación. La elección se contrasta con todas las preguntas del caso."""
import hashlib
import json
from typing import Dict

from app.eee_gate import apply_gate
from lex_domus.flagger import REMEDIES, addressed_flags
from lex_domus.retriever import matches_reference
from metrics_eee.scorer import score_eee

_ISSUES = {
    "renuncia moral general": "morales",
    "territorialidad ambigua": "territorialidad",
    "modalidades genéricas": "modalidades",
    "cesión futura genérica": "obras_futuras",
}
_LABELS = {
    "alcance": "derechos de explotación", "morales": "derechos morales",
    "temporalidad": "plazo", "territorialidad": "territorio",
    "modalidades": "modalidades de explotación", "obras_futuras": "obras futuras",
    "exclusividad": "exclusividad",
}


def _anchors(item):
    ref = item["node"].get("encaje_ref")
    if not ref:
        return []
    return [c for c in item["retrieval"]["citations"]
            if matches_reference(c, ref) and c["meta"].get("ref_url")
            and c["meta"].get("pinpoint") and c["meta"].get("line_start")][:2]


def _lines(result, jurisdiction):
    items = result["per_node"]
    if not result.get("in_scope") or not any(_anchors(i) for i in items):
        return []
    topics = [i["node"].get("issue", "") for i in items]
    if "alcance" not in topics:
        return []
    alerts = result.get("flags", [])
    risks = {_ISSUES[f] for f in alerts if f in _ISSUES}
    focus = [key for key in ("morales", "obras_futuras", "modalidades",
                            "exclusividad", "territorialidad", "temporalidad")
             if key in topics and (not risks or key in risks)]
    main = (focus or ["alcance"])[0]
    focus_text = _LABELS[main]
    all_topics = set(topics)
    business = {"alcance", "temporalidad", "territorialidad", "modalidades", "exclusividad"} & all_topics
    if main in business and len(business) > 1:
        business.remove(main)
    if not risks and business == all_topics:
        business = {"alcance"}
    lines = []

    def make(key, title, thesis, objection, action, selected):
        indices = [j for j, topic in enumerate(topics) if topic in selected]
        addressed = [f for f in alerts if _ISSUES.get(f) in selected and f in REMEDIES]
        proposals = [REMEDIES[f].get(jurisdiction) or REMEDIES[f]["default"] for f in addressed]
        if not any(_anchors(items[j]) for j in indices):
            proposal = "Pedir una fuente aplicable antes de redactar o aceptar este punto."
        elif key == "redraft":
            proposal = result["alternative_clause"]
        else:
            proposal = " ".join([action, *proposals])
        steps, sources = [], {}
        for j in indices:
            item = items[j]
            node = item["node"]
            cited = []
            for c in _anchors(item):
                meta = c["meta"]
                doc = meta["doc_id"]
                sources[doc] = {k: meta[k] for k in ("ref_label", "ref_url", "line_start", "line_end", "doc_id")}
                cited.append(doc)
            steps.append({"index": j, "question": node["pregunta"], "reason": node.get("motivo"),
                          "action": node.get("alternativa"), "documents": cited})
        # Mostrar primero los preceptos que respaldan los riesgos concretos.
        featured = [doc for step in steps if topics[step["index"]] in risks
                    for doc in step["documents"][:1]]
        refs = [sources[k] for k in dict.fromkeys([*featured, *sources])]
        lines.append({"id": key, "title": title, "thesis": thesis, "objection": objection,
                      "action": action, "proposal": proposal, "steps": steps,
                      "references": refs})

    first = next(i["node"] for i in items if i["node"].get("issue") == main)
    risk_text = next((f for f in alerts if _ISSUES.get(f) == main), "")
    reason = (f"Revisaría la posible {risk_text}." if risk_text else first["pregunta"])
    lead = f"{reason} Separaría la cuestión de {focus_text} antes de aceptar el resto."
    preserve = ("Mantendría solo los actos de explotación que las partes puedan identificar y justificar. "
                "Dejaría en suspenso los demás.")
    rewrite = ("Reuniría en una nueva redacción los derechos, sus límites y las condiciones pendientes de acuerdo."
               + (" Exigiría una respuesta expresa a cada alerta." if alerts else " Conservaría lo ya pactado al precisar cada límite."))
    if jurisdiction == "ES":
        if "renuncia moral general" in alerts:
            lead = ("Retiraría la renuncia general. El artículo 14 protege derechos irrenunciables del autor. "
                    "Negociaría por separado los cambios concretos en la obra.")
        elif "cesión futura genérica" in alerts and main == "obras_futuras":
            lead = ("Separaría las obras ya identificadas de las futuras. El artículo 43.3 impide ceder "
                    "en bloque los derechos sobre toda la producción futura del autor.")
        if "modalidades genéricas" in alerts and "modalidades" in business:
            preserve = ("Conservaría los usos identificados. La referencia a soportes por conocer no basta para "
                        "incluir medios desconocidos al pactar la cesión. Negociaría cada ampliación aparte.")
        if "territorialidad ambigua" in alerts:
            rewrite = ("Sustituiría «worldwide» o su equivalente por un ámbito acordado y precisaría los usos y el plazo. "
                       "Revisaría junto con las partes qué facultades quedan reservadas al autor.")
    if not any(_anchors(i) for i in items if i["node"].get("issue") == main):
        lead = f"Suspendería la decisión sobre {focus_text}. Falta en el corpus una norma aplicable que permita resolverla."

    make("reserve", "Reservar el punto en disputa",
         lead,
         "Una reserva aislada puede dejar sin resolver el alcance de otros usos de la obra.",
         (first["alternativa"] or "Pedir una aclaración").rstrip(".") + ".", {main})
    make("limit", "Conservar los usos concretos",
         preserve,
         f"Acotar los usos no resuelve por sí solo la cuestión de {focus_text}.",
         "Enumerar cada uso autorizado y el límite de la autorización. Pedir un nuevo acuerdo para ampliarla.", business)
    make("redraft", "Renegociar la cláusula completa",
         rewrite,
         "Reabrir todo el acuerdo puede retrasar usos que ya están suficientemente definidos.",
         "Contrastar la nueva redacción con cada pregunta y cerrar los términos pendientes con ambas partes.", all_topics)
    return lines


def build_reasoning(result, clause, jurisdiction):
    lines = _lines(result, jurisdiction)
    content = [hashlib.sha256(c["text"].encode()).hexdigest()
               for item in result["per_node"] for c in _anchors(item)]
    data = {"version": 1, "clause": clause, "jurisdiction": jurisdiction, "content": content,
            "flags": result["flags"], "lines": lines}
    digest = hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    source = "rules"
    # La generación opcional solo amplía la argumentación. Ni el proveedor ni
    # el cliente pueden sustituir las fuentes, las propuestas o las notas.
    drafts = result.get("opinion", {}).pop("deliberation", None)
    if (result.get("engine") == "LLM" and result["gate"]["status"] == "OK"
            and lines and isinstance(drafts, dict)):
        texts = [drafts.get(line["id"]) for line in lines]
        if all(isinstance(t, str) and 30 <= len(t.strip()) <= 500 for t in texts) and len(set(texts)) == 3:
            for line, text in zip(lines, texts):
                line["argument"] = text.strip()
            source = "llm"
    return {"case_id": digest, "lines": lines, "source": source}


def evaluate_choice(result: Dict, choice: str, policy: Dict):
    lines = result["reasoning"]["lines"]
    line = next((entry for entry in lines if entry["id"] == choice), None)
    if line is None:
        raise ValueError("No hay una línea evaluable para esta selección.")
    selected = {s["index"] for s in line["steps"]}
    nodes = []
    for j, item in enumerate(result["per_node"]):
        cites = _anchors(item) if j in selected else []
        nodes.append({"node": item["node"], "retrieval": {
            "status": "OK" if cites else "NO_EVIDENCE", "citations": cites}})
    # Se conserva el denominador del expediente. Omitir una pregunta no la resuelve.
    other = next(x for x in lines if x["id"] != choice)
    opinion = {"devils_advocate": {"hipotesis": line["objection"], "lectura": other["thesis"]}}
    score = score_eee(nodes, result["flags"], opinion, line["proposal"], policy)
    review = {"EEE": score, "per_node": nodes, "in_scope": result["in_scope"]}
    apply_gate(review, policy)
    if result["gate"]["status"] != "OK" and review["gate"]["status"] == "OK":
        review["gate"] = result["gate"]
    detail = score["detail"]
    detail["riesgos_abordados"] = addressed_flags(result["flags"], line["proposal"])
    detail["contraste"] = other["title"]
    if detail["flags_sin_remedio"] and review["gate"]["status"] == "OK":
        review["gate"] = {"status": "NO_CONCLUYENTE",
                          "reason": "La línea deja alguna alerta sin respuesta."}
    return {"case_id": result["reasoning"]["case_id"], "choice": choice,
            "EEE": score, "gate": review["gate"], "version": "EEE-linea-1"}
