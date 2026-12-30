# LexDomus–PI — MVP (RAGA+MCP)

**Objetivo:** asistente jurídico deliberativo para cesión/licencia de DPI con trazabilidad (EEE-Gate v2), recuperación con cita al artículo y políticas de gobernanza (AI Act).

![Reforms Watch](https://github.com/jftmames/lexdomus-pi/actions/workflows/reforms-watch.yml/badge.svg)
![EEE Health](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/jftmames/lexdomus-pi/main/data/status/eee_shield.json)


## Módulos
- **verdiktia/**: descomposición de la cláusula en preguntas, cada una con el artículo que la gobierna (Planner / Devil’s Advocate).
- **lex_domus/**: recuperación BM25 sobre el corpus oficial troceado por artículos, más el artículo anclado de cada pregunta, con los filtros de `policy.yaml` (fuente, jurisdicción, cita con artículo). La búsqueda densa (FAISS) no está activa.
- **metrics_eee/**: EEE (T trazabilidad, J justificación, P ponderación) y *ledger* JSONL encadenado con sha256.
- **app/**: pipeline, puerta EEE (`OK` / `NO_CONCLUYENTE` con motivo) y registro de los actos humanos (primera lectura, segunda lectura y firma).
- **api/**: API FastAPI (`/analyze`, `/evaluate`, `/acts`, `/health`).
- **web/**: interfaz Next.js.
- **policies/**: `policy.yaml` (fuentes, vigencia, jurisdicción, privacidad).
- **prompts/**: plantillas de *prompting* por agente.
- **templates/**: plantillas de cláusula y resumen A2J.
- **data/**, **indices/**: corpus e índices.
- **tests/**: pruebas (`python -m pytest -q tests`) y casos frontera (`python -m tests.smoke`).

## Arranque rápido (si decides ejecutarlo)
```bash
pip install -r requirements.txt -r requirements.api.txt
uvicorn api.main:app --reload          # API en http://localhost:8000
cd web && npm install && npm run dev   # interfaz en http://localhost:3000
```

Para regenerar el corpus troceado y el índice: `python scripts/ingest.py && python scripts/build_index.py`.

Métricas objetivo (V1)

Cobertura citada ≥ 90%

EEE: T≥4.5, J≥4.0, P≥4.0 (sobre 5)

p95 latencia ≤ 12 s (índice local)

0 PII/biométrico en muestreo de 1.000 outputs


---

# 3) Políticas de gobernanza

### 3.1 `policies/policy.yaml`
**Path:** `policies/policy.yaml`
```yaml
version: 1.0
updated: 2025-10-13

ai_act:
  risk_class: "limited"
  human_oversight: true
  transparency_notice: true

sources:
  allowed:
    - "BOE"
    - "EUR-Lex"
    - "WIPO/OMPI"
    - "USC (Cornell/LII)"
  denied:
    - "wikis no oficiales"
    - "blogs sin revisión"
    - "datasets con imágenes personales"

temporal_vigency:
  snapshot_mode: true
  min_publication_year: 1990
  warn_on_amendments: true

jurisdictions: ["ES","EU","US","INT"]

privacy:
  block_personal_data: true
  block_biometrics: true
  pre_index_filters: ["faces","signatures","emails","phones","addresses"]
  pre_prompt_sanitization: true
  deny_on_privacy_violation: true

rag:
  retrieval:
    top_k: 8
    hybrid: false          # BM25 + artículo anclado de cada pregunta; el denso (FAISS) no está activo
    hyde: false            # no implementado
    rerank: "none"         # no implementado
  thresholds:
    min_citations: 2
    require_pinpoint: true # art./apartado/párrafo
  generation:
    source_required: true  # sin fuentes -> 'No concluyente'
    max_context_chars: 12000

eee_gate:
  min_T: 4.5
  min_J: 4.0
  min_P: 4.0
  enforce_no_conclusion_if_insufficient: true
  penalize_vague_citations: true

logging:
  jsonl_chain: true
  hashing: "sha256"
  redact_pii_preview: true
