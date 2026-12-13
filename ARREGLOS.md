# Arreglos de diciembre de 2026

Qué cambia y por qué. Todo está cubierto por `tests/test_gate.py` (`python -m pytest -q tests/`).

## 1. Las citas recuperan su origen
- `lex_domus/retriever.py`: los metadatos de cada fragmento (artículo, fuente, enlace, líneas) se leían de un campo `meta` que el ingest no crea; ahora se leen de donde están. Cada cita llega con su artículo y su enlace.
- Nueva recuperación anclada (`retrieve_by_reference`): cada pregunta trae primero el artículo que declara aplicable (`encaje_ref`), buscándolo por su encabezado en el texto oficial. El campo `anchor` dice por qué artículo se trajo cada cita.
- `app/pipeline.py`: las preguntas usaban la clave `question`, pero los nodos traen `pregunta`; la búsqueda nunca usaba la pregunta y todos los nodos recibían las mismas citas.
- `lex_domus/rag_pipeline.py`: la búsqueda textual respeta la jurisdicción (una consulta para US ya no cita la LPI), descarta los `*_excerpt` (resúmenes, no texto oficial) y, como pide la política, exige artículo concreto.
- `policies/policy.yaml`: el archivo se llamaba `policy.yam` y estaba vacío, así que la política de gobernanza nunca se aplicaba. Se ha restaurado con el contenido que documenta el README. **Borra `policies/policy.yam`.** El resultado indica en `policy_source` qué política se usó.

## 2. EEE mide y la puerta decide
- `metrics_eee/scorer.py`: antes el cálculo fallaba en silencio y devolvía siempre T=1, J=2, P=2. Ahora:
  - **T**: parte de las citas en que se apoya el dictamen que es verificable (fuente permitida, artículo, enlace y texto oficial).
  - **J**: parte de las preguntas cuya evidencia contiene el artículo que las gobierna. Si el corpus no tiene la norma para esa jurisdicción, la pregunta cuenta como no justificada.
  - **P**: si hay lectura alternativa (abogado del diablo) y si la cláusula alternativa responde a cada riesgo detectado.
  - `detail` explica cada cifra.
- `app/eee_gate.py` ya se llama desde el pipeline: `OK` solo si se superan los umbrales de `policy.yaml`, hay citas suficientes y la cláusula es de propiedad intelectual. Si no, `NO_CONCLUYENTE` con el motivo, que también encabeza el dictamen.
- Si el cálculo de EEE falla, el resultado lo dice y la puerta no da `OK`.

## 3. Registro, alternativa y preguntas
- `metrics_eee/logger.py`: el pipeline llamaba al registro con argumentos que no existían y el error se tragaba; no se escribía nada. Ahora cada análisis se añade al ledger encadenado (`data/logs/ledger.jsonl`, o la ruta de `LEXDOMUS_LEDGER`; `LEXDOMUS_LOG=0` lo desactiva). `verify_chain()` comprueba que nadie lo ha alterado. El resultado incluye `log.status` y `log.hash`.
- `lex_domus/flagger.py`: la cláusula alternativa se construye a partir de los riesgos detectados (con su artículo: LPI 14, 43.2, 43.3, 43.5) y deja entre corchetes lo que deben decidir las partes.
- `verdiktia/inquiry_engine.py`: las preguntas salen de la cláusula (riesgos detectados y elementos mencionados) y de la jurisdicción, cada una con su `encaje_ref` y su `motivo`. En ES se pregunta siempre por plazo y territorio, porque si faltan aplica el art. 43.2 LPI.

## 4. Interfaz
- `web/components/ResultView.tsx`: muestra el motivo de la puerta y enlaza cada cita a su artículo.

## Pendiente
- Búsqueda textual: sigue siendo por coincidencia de palabras; el índice BM25 ya construido no se usa.
- Corpus: el `berne_full`, el `es_lpi` y otros documentos traen restos de menús de las webs; `eu_infosoc_full.txt` está vacío; el ingest etiqueta cada fragmento por la primera mención de un artículo (a veces una remisión).
- README: habla de una interfaz Streamlit y de búsqueda híbrida que no existen.
