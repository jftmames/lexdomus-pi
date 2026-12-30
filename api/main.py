# api/main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from time import perf_counter
from pathlib import Path
from typing import Literal, Optional
import sys, os

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Carga pipeline de tu MVP
from app.pipeline import analyze_clause

# Opcional: MCP health si está presente
try:
    from mcp.registry import health as mcp_health, list_connectors
    HAS_MCP = True
except Exception:
    HAS_MCP = False

class AnalyzeIn(BaseModel):
    clause: str
    jurisdiction: str

app = FastAPI(title="LexDomus-PI API", version="1.0.0")

# CORS abierto para demos (restringe en prod con NEXT_PUBLIC_WEB_ORIGIN)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- NUEVA RUTA PARA CORREGIR EL 404 EN LA HOME ---
@app.get("/")
def read_root():
    return {"message": "LexDomus API is running. Go to /docs for Swagger UI."}
# --------------------------------------------------

@app.get("/health")
def health():
    data = {
        "status": "ok",
        "has_mcp": HAS_MCP,
        "connectors": list_connectors() if HAS_MCP else {},
        "indices": {
            "chunks": (ROOT / "data" / "docs_chunks" / "chunks.jsonl").exists(),
            "faiss": (ROOT / "indices" / "faiss.index").exists(),
            "bm25": (ROOT / "indices" / "bm25.pkl").exists(),
        },
        # En producción: BM25 en memoria sobre chunks.jsonl + artículo anclado de cada pregunta.
        "retrieval": "bm25+anclaje",
    }
    if HAS_MCP:
        try:
            data["mcp_corpus"] = mcp_health("corpus")
        except Exception:
            pass
    return data

@app.post("/analyze")
def analyze(body: AnalyzeIn):
    t0 = perf_counter()
    try:
        res = analyze_clause(body.clause, body.jurisdiction)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {e}")
    res["latency_ms"] = round((perf_counter() - t0) * 1000.0, 2)
    return res


class ReviewIn(AnalyzeIn):
    case_id: str
    choice: str


@app.post("/evaluate")
def evaluate(body: ReviewIn):
    """La persona elige. El servidor reconstruye las pruebas sin aceptar notas del cliente."""
    from app.reasoning import evaluate_choice
    from lex_domus.rag_pipeline import load_policy
    result = analyze_clause(body.clause, body.jurisdiction, review_only=True)
    if body.case_id != result["reasoning"]["case_id"]:
        raise HTTPException(status_code=409, detail="El análisis ha cambiado. Vuelve a analizar la cláusula.")
    try:
        return evaluate_choice(result, body.choice, load_policy())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class ActIn(BaseModel):
    # Solo huellas y decisiones. Cualquier otro campo se rechaza: el servidor
    # no recibe el texto de las revisiones ni quién las hace.
    model_config = ConfigDict(extra="forbid")
    dossier: str = Field(pattern=r"^[A-Za-z0-9_.\-]{1,120}$")
    kind: Literal["primera_lectura", "segunda_lectura", "firma"]
    decision: str = Field(max_length=20)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    prev: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")


@app.post("/acts")
def acts(body: ActIn):
    """Constancia de un acto humano (primera lectura, segunda lectura o firma)
    en el registro encadenado. El contenido del acto se queda con quien lo hace."""
    from app.acts import ActRefused, record_act
    try:
        return record_act(body.dossier, body.kind, body.decision, body.digest, body.prev)
    except ActRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
