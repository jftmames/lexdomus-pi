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

## 5. Corpus limpio y troceado por artículos (segunda tanda)
- `scripts/ingest.py` reescrito: un fragmento por artículo (o por parte de un artículo largo), con su encabezado, su etiqueta (`LPI art. 43`, `Berna art. 6bis`, `InfoSoc art. 2`, `17 USC §201(d)`), el enlace directo al artículo en el BOE (`#a43`) y las líneas exactas del fichero de origen. Identificadores estables (`es_lpi_full#art43`).
- Fuera menús, avisos y pies de las webs (BOE, EUR-Lex, OMPI, Cornell). Las notas de modificación del BOE pasan al campo `notas` del fragmento. En EE. UU. se separa el texto legal de las notas históricas, que no se citan como ley.
- Se retiran del corpus los extractos redactados a mano (`*_excerpt`), una página del BOE que no era la LPI (`es_lpi.txt`), un menú de la OMPI (`berne.txt`) y un duplicado (`us_usc_17.txt`). Los índices FAISS, desalineados con el corpus nuevo, se borran.
- `scripts/fetch_corpus.py`: si una web devuelve una página sin el texto legal (EUR-Lex devolvía 0 caracteres), se conserva la copia anterior. Ya no genera extractos.

## 6. Búsqueda BM25 en producción
- `lex_domus/retriever.py` usa BM25 (rank-bm25) en memoria sobre encabezado + texto, con el tokenizador común de `lex_domus/text.py` (sin acentos, sin palabras vacías, plurales reducidos). `scripts/build_index.py` usa el mismo tokenizador.
- Cada pregunta busca con su texto y el de la cláusula.
- Las evaluaciones automáticas (insignia, casos frontera, evaluación con LLM) ya no escriben en el ledger, que queda para los análisis reales. La insignia se ha recalculado con el sistema actual: 80 %.
- `tests/test_corpus.py` comprueba que no queda ruido web, que cada fragmento tiene etiqueta y enlace, y que la búsqueda encuentra el artículo correcto (LPI 14, LPI 43, Berna 6bis, InfoSoc 2, 17 USC §201).

## Pendiente
- `eu_infosoc_full.txt` sigue vacío porque EUR-Lex bloquea la descarga automática; se usa `eu_infosoc.txt`, que sí tiene el texto.
- Búsqueda densa (FAISS) y reordenación: no activas (el servidor gratuito de Render no tiene memoria para los modelos).
