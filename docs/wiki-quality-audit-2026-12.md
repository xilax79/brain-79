# Calidad de la wiki `.brain-79/` sobre `main`: auditoría compilada y plan de mejora

- **Baseline**: `main` en `15f61852b64ec6f032ddc119577457f3bc963035` («docs: rewrite README, add llms.txt, approve handoff-removal spec», 2026-12-18).
- **Fecha de esta compilación**: 2026-12-18.
- **Fuentes compiladas**: (1) informe previo de Antigravity sobre `main` (`~/.gemini/antigravity-cli/brain/39d58ecd-1ebd-4718-ba2e-cb870e00a340/wiki_quality_audit_main.md`, nota 7,8/10); (2) réplica independiente de `deepseek-v4.1-flash` high vía Orca (nota 6,8/10); (3) réplica independiente de `subq-savant-1.4-free` high vía Orca (nota 6,6/10). Las dos réplicas recibieron un prompt mejorado que exigía medir antes de leer el informe previo, verificar F-01..F-10 con evidencia propia, auditar la recuperación con tareas de muestra y separar defectos de producto, de proceso generador, de desvío humano y de diseño del schema.
- **Verificación del coordinador**: se recontaron las cicatrices sobre `main` (65 líneas en 19 artículos, script reproducible en el anexo), se confirmaron en código la expansión 1-hop sin truncar con score fijo `50.0` (`src/brain79/core/context.py:616-619`), el truncado a 50 ítems del reporte de texto de `lint` (`src/brain79/core/lint.py:31`), la divergencia plantilla/repo de `SCHEMA.md` y la salida en español de `context` (`context.py:682,699`).
- **Limitaciones**: los clones frescos usados para medir no contienen el índice FTS5 (`.brain-79/.cache/fts5.sqlite3`, git-ignored), así que la recuperación se midió por el fallback TF-IDF; la mecánica de presupuesto y expansión no depende de ello, pero el ranking exacto puede variar con FTS5 construido. Varios conteos dependen del método y se reportan como rango con su metodología (anexo).

## Resumen ejecutivo

**Nota consolidada: 6,7/10** — mediana de las dos réplicas (6,6 y 6,8); el 7,8 previo no evaluaba la recuperación con tarea ni la suite completa y subestimó las cicatrices.

| Dimensión | Informe previo | DeepSeek | SubQ | Consolidado |
|---|---:|---:|---:|---:|
| Mecánica y estructura | 9,5 | 9,0 | 9,5 | **9,3** |
| Sincronización wiki↔repo | 6,5 | 6,0 | 5,5 | **5,8** |
| Síntesis y prosa | 6,8 | 6,3 | 5,5 | **5,9** |
| Recuperación (`orient`/`context`) | no evaluada | 6,5 | 6,0 | **6,3** |
| **Global** | **7,8** | **6,8** | **6,6** | **6,7** |

El diagnóstico central, confirmado por las tres auditorías, es doble:

1. **Lo que el producto verifica mecánicamente está casi perfecto**: `lint --strict` en verde, 0 enlaces rotos, 0 huérfanos, índices jerárquicos sin desync, 70/70 backlinks, 52/52 módulos de `src/brain79/**/*.py` gobernados y `schema_version: 3` alineado con el binario.
2. **Lo que el producto no verifica se degrada**: el generador gradual satisface el Hard Session Ripple Gate y el AST Guard C con el mínimo esfuerzo —notas de proceso añadidas al final de los artículos («cicatrices de destilación»), a veces copiando mensajes crudos del validador—, `main` está en rojo (falla `ci-check` y 4 tests deterministas por un commit directo que eludió `session_commit`) y la recuperación con tarea satura el presupuesto de `orient` con expansión de grafo sin acotar.

La wiki no es óptima. Es estructuralmente sólida y semánticamente floja, y parte de la flojedad es inducida por el propio producto: todo invariante que `SCHEMA.md` declara en prosa pero ningún validador exige (síntesis en sitio, firmas con parámetros, `applies_to` en ADRs, tamaño preventivo) termina violado.

## Perfil mínimo extraído de la wiki

Para fijar el objeto auditado: `brain-79` v0.22.0 (pre-GA `0.y.z`, ADR-017) es un protocolo determinista de memoria para agentes sobre Markdown plano en `.brain-79/` dentro de Git, sin base de datos externa ni embeddings. El modelo de sesión es de dos llamadas: `brain79_orient` al inicio (presupuesto de 64.000 caracteres, ranking de 3 señales: `applies_to`, FTS5/TF-IDF y expansión de ADRs a 1 salto) y `brain79_session_commit` al cierre (validación de schema, AST Guard C y ripple gate). Hay 9 herramientas MCP como subconjunto estricto de 27 subcomandos CLI. El almacenamiento es `schema_version: 3`, índices jerárquicos, `drift.lock` v2.0 trackeado y frontmatter sin hashes. Corpus en `main`: **70 artículos, 306.794 bytes** (1 product, 7 architecture, 13 features, 24 decisions, 21 changelog, 4 topics; 68 activos y 2 archivados).

## Medición base sobre `main` (`15f6185`)

| Medición | Resultado | Exit |
|---|---|---:|
| `brain79 lint --strict` | 0 errores, 0 warnings, 58 info (3 drift + 55 `uncovered_source_files`) | 0 |
| `brain79 ci-check --enforcement strict` | FAILED: 3 ítems de drift en 2 artículos (`architecture/current-state.md`, `decisions/adr-013-...md`) por `README.md` | 1 |
| `pytest tests/test_specs_governance.py` | 1 failed, 7 passed (`test_repository_specs_comply_with_adr_019`) | 1 |
| `pytest tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification` | falla por los mismos 3 drifts | 1 |
| `pytest -q` completo (solo SubQ lo ejecutó) | 5 failed, 1078 passed, 3 skipped; 4 fallos deterministas atribuibles al commit `15f6185` y 1 de latencia SLA-1 sensible al entorno (fallback sin FTS5), que no se cuenta como defecto confirmado | 1 |
| Gobernanza `src/brain79/**/*.py` | 52/52 (100%) | — |
| Gobernanza `src/brain79/templates/*.md` | 0/6 (0%); solo `templates/__init__.py` está gobernado | — |
| Tamaño vs `MAX_ARTICLE_BYTES = 20_480` | máximo `architecture/roadmap-industrial-scale.md` con 20.456 B (**24 B de headroom**, 99,88%); mediana 3.261 B, un solo artículo sobre el 85% | — |
| `orient` sin tarea | 8.296 caracteres (13,0% del presupuesto) | 0 |
| `orient --task` (13 consultas entre ambas réplicas) | 53.983–64.322 caracteres (84,3–100,5% del presupuesto); un caso supera el cap nominal | 0 |

## Verificación del informe previo (F-01..F-10)

| ID | Adjudicación consolidada | Evidencia |
|---|---|---|
| F-01 cicatrices append-only | **Confirmado y amplificado**: 65 líneas en 19 artículos (no 52/15), 14 en 4 ADRs, 10 con ecos literales de diagnóstico | `product/overview.md` 8, `architecture/current-state.md` 7, `features/session-triage-...md` 6; `organizational-enforcement.md:76` y `current-state.md:80` contienen `(added public symbol '...')` y `(it has unresolved drift targeting ...)` |
| F-02 drift y contrato ADR-019 rotos | **Confirmado y amplificado**, con un sub-detalle refutado: el spec sí usa `spec_schema: 2`, pero los errores del validador son subdirectorio `specs/evidence/` no permitido, falta `related_wiki`, falta `- **R-X.Y**:` y 20 AC sin `Verifies: R-X.Y`; no se menciona `spec_schema` | `ci-check` exit 1; `test_specs_governance.py` exit 1; `test_golden_wiki_blueprint_verification` también falla |
| F-03 roadmap a 24 B del techo | **Confirmado** | 20.456/20.480 B; `applies_to: [".brain-79/features/*.md"]` en `roadmap-industrial-scale.md:6-7` |
| F-04 ADRs Class-1 mutados como living manuals | **Confirmado** | ADR-010..013 con `applies_to` sobre código caliente contra ADR-018:32-36 («strictly append-only»); ADR-013 aún afirma `__version__ = "2.0.0"` |
| F-05 docs raíz congelados en v0.16 | **Confirmado y ampliado**: `ARCHITECTURE.md`/`USER_GUIDE.md` dicen 26 CLI (son 27), documentan `.drift_manifest.json` como almacén primario, prescriben `[← Volver al Índice]`, omiten 14 de 52 módulos y describen `doctor` como 7-point (son 9 checks); sin cambios desde 2026-11-26 | `ARCHITECTURE.md:49,67,189,225`; `USER_GUIDE.md:40,220,268,294,359`; drift unidireccional no lo detecta |
| F-06 fase 22 under-documentada | **Matizado**: los manuales de feature gobernantes sí omiten 4 de 5 capacidades (`content_hash_cache.py` solo en `applies_to`, `BoundedFifoDict` solo en una cicatriz), pero `architecture/roadmap-industrial-scale.md:153-158` y `current-state.md:63` sí las describen en resumen. El déficit es de prosa canónica en el manual dueño, no ausencia total | `features/hot-path-performance.md:23-25` solo documenta FTS5 |
| F-07 firmas públicas sin parámetros | **Confirmado**; la cifra exacta depende del método: DeepSeek e informe previo miden 18/249 (7,2%) con firma; SubQ mide 6/90 (6,7%) entre los mencionados con ventana estricta. En cualquier método, muy por debajo de lo que exige `SCHEMA.md:112-114` | Guard C (`session_commit.py:610-643`) exige que el artículo cambie, no que mencione el símbolo ni sus parámetros |
| F-08 higiene ADR y claims obsoletos | **Confirmado y ampliado**: 24/24 `accepted`, 0 `superseded`, 0 `supersedes:` pese a supersesiones declaradas en prosa (020→001, 017→013, 023→012, 024→008); conteos de CLI contradictorios 24/26/27 según el documento; `features/mcp-server.md:21` dice «26-command» | `decisions/INDEX.md:29` dice «24-command CLI» |
| F-09 cobertura y ruido del linter | **Confirmado y actualizado**: plantillas de protocolo 0/6 sin gobernar; 55 `uncovered_source_files` = 51 fixtures vendoreados + 4 módulos reales de `benchmarks/`; `stats.coverage_pct` 17,8% con denominador distinto al del linter | `lint_organizational.py:1274-1301` no excluye `benchmarks/` ni sub-repos con `.brain-79` anidado |
| F-10 estilo y formato | **Confirmado en lo sustantivo, matizado en headings**: 4 patrones de H1 en ADRs que desordenan `decisions/INDEX.md` (ADR-018/019 tras ADR-024); regla de minúscula tras dos puntos violada en ~80–102 líneas según regex (23 artículos). Los headings en sí no muestran Title Case masivo y los backlinks están 70/70 correctos; «Volver al Índice» solo aparece en snippets históricos | ADR-015; `frontmatter.py:1114-1189` (`normalize_bullet_colons` solo cubre una whitelist parcial) |
| Inventario «orient footprint 8.394 chars (13,1%)» | **Desactualizado por contexto**: correcto solo sin tarea (8.296–8.394); con tarea real consume 84–100% del presupuesto | ver hallazgo H-07 |

## Hallazgos consolidados

Causa raíz: **[P]** producto brain79, **[G]** proceso generador gradual, **[H]** desvío humano fuera de `session_commit`, **[S]** diseño del schema.

### H-01 (P0) Cicatrices de destilación y eco de diagnósticos crudos — [G] + [P]

65 párrafos de procedencia (`SPEC-*`, `Phase * closure/fix`, `digests restamped by...`) pegados al final de 19 artículos, incluidos 4 ADRs, y en dos casos insertados a mitad de una lista numerada (`features/organizational-enforcement.md:39,41`). Diez líneas contienen literalmente mensajes internos de la herramienta (`added public symbol '...`, `has unresolved drift targeting ...`, `changed public signature for '...`). La causa es estructural: `check_temporal_contamination` solo inspecciona `summary`, H1 y H2/H3, se limita a `features/`, `architecture/` y `product/`, exime roadmaps y nunca mira `decisions/` ni el cuerpo en prosa (`lint_organizational.py:1405-1494`). El generador evade el linter por diseño y satisface el ripple gate con texto de proceso en vez de síntesis.

### H-02 (P0) `main` en rojo por desvío fuera de `session_commit` — [H] + [S]

El commit `15f6185` reescribió `README.md`, añadió `llms.txt` y creó `specs/2026-12-remove-handoff-feature.md` + 17 archivos en `specs/evidence/` tocando cero archivos de `.brain-79/`. Consecuencias deterministas: `ci-check` exit 1, `test_specs_governance` exit 1, golden blueprint en rojo, `test_phase11_release_docs` en rojo (frase `9 hot-path tools` desaparecida del README) y `test_public_readiness` en rojo (7 archivos de `specs/evidence/` con rutas absolutas del propietario). ADR-019 y `spec_schema: 2` (spec79) quedaron como contratos contradictorios sin ADR que los reconciliara. El mecanismo de drift funcionó (detectó el cambio); el proceso lo eludió.

### H-03 (P0/P1) Pared de capacidad en el roadmap y hub de escritura forzada — [G] + [S]

`architecture/roadmap-industrial-scale.md` está a 24 B del techo de 20.480 B y declara `applies_to: [".brain-79/features/*.md"]`, de modo que toda edición de cualquier feature dispara el ripple gate sobre un archivo que ya no admite ni una frase. Mezcla fases cerradas (duplicando `changelog/`) con backlog futuro y 5 cicatrices. No existe aviso preventivo al 85% ni regla de capa que impida a un roadmap gobernar otras secciones.

### H-04 (P1) Ontología de ADRs contradictoria y ciclo de vida sin modelar — [S] + [G]

Cuatro ADRs (010–013) declaran `applies_to` sobre `server.py`, `orient.py`, `README.md`, etc., lo que los convierte en hubs de mutación permanente contra la definición Class-1 inmutable de ADR-018, y explica 14 de las 65 cicatrices. A la vez, ningún ADR está `superseded` ni declara `supersedes:` pese a cuatro supersesiones reales narradas en prosa, así que la señal 3 de `orient` no puede priorizar al sucesor vigente. Los hubs resultantes son severos: `server.py` gobernado por 6 artículos, `dispatch.py` por 5, `orient.py` por 5–6 según se cuente el artículo archivado.

### H-05 (P1) Documentos raíz en split-brain y drift unidireccional — [H] + [P]

`ARCHITECTURE.md` y `USER_GUIDE.md` están congelados en 2026-11-26 (v0.16) pese a estar gobernados por `current-state.md` y ADR-013. El drift compara «¿cambió el objetivo después del artículo?», nunca «¿sigue siendo verdad el objetivo?»: como nadie editó esos documentos, `drift.lock` permanece conforme aunque su contenido sea falso hoy. Síntoma hermano: 7 artículos tienen cicatrices fechadas 2026-12-17 con `last_updated` de 2026-11-26, y el `doctor.py:104` de `main` aún dice «7-point» en su docstring.

### H-06 (P1) Profundidad semántica insuficiente en manuales gobernantes — [G] + [P]

Guard C obliga a tocar el artículo cuando cambia una firma pública, pero no verifica que el nuevo texto la mencione: por eso solo ~7% de las 249 funciones públicas tienen parámetros documentados y constantes clave como `MAX_ARTICLE_BYTES` no aparecen en ningún manual, contra la regla explícita de `SCHEMA.md:112-114`. En paralelo, capacidades de la fase 22 (`content_hash_cache`, prefix-bucket en `WorkspaceIndex`, `ci-check` diff-scoped, snapshot de lint en una pasada, `BoundedFifoDict`) no tienen prosa canónica en el manual de feature que gobierna cada módulo; existen resúmenes en `roadmap`/`current-state`, que es donde el generador deja cicatrices en vez de documentar en el dueño.

### H-07 (P1) Recuperación con tarea: expansión sin acotar y presupuesto saturado — [P]

`context.py:560` declara «UNBOUNDED SIGNAL 1» y `:616-619` añade todas las expansiones 1-hop sin truncar con score fijo `50.0`, por encima de los scores keyword. Efectos medidos en 13 consultas: `orient --task` consume 84–100% de los 64.000 caracteres en cualquier tarea (ya no selecciona, llena), un caso lo supera (64.322), `--max-articles 1|2|4|8` no cambia el resultado (siempre 13 artículos en la consulta de SubQ), `context --top-n 3` devuelve 11–21 entradas con mayoría de grafo, ADRs genéricos (`adr-010` en 8/8 consultas de SubQ) desplazan gobernantes reales (`mcp-server`, `adr-016`, `transitive-drift...` ausentes en casos concretos) y el informe lista scores desordenados con salida de usuario parcialmente en español (`context.py:682,699`) en un producto que migró su prosa a inglés en v0.12. La señal 1 determinista por `applies_to` sí acierta: el gobernante del path pedido aparece entre los dos primeros en las consultas con paths. El defecto es de ranking y de semántica de `top_n`, no del contenido wiki.

### H-08 (P1) Cobertura gobernada incompleta y métricas de cobertura incoherentes — [P] + [G]

Las 6 plantillas de protocolo que el producto inyecta en repos ajenos (`src/brain79/templates/*.md`, incluido el `SCHEMA.md` normativo) tienen 0% de gobernanza: editarlas no dispara drift. `llms.txt`, `CHANGELOG.md` raíz y `.github/workflows/*.yml` tampoco están gobernados. Simétricamente, el linter grita 55 falsos «sin gobernar» (51 fixtures de benchmark con wiki anidado propio) mientras `stats` reporta 17,8% de cobertura mezclando tests, scripts y fixtures en el denominador: la señal útil (4 módulos reales de `benchmarks/anti_rot/contracts/`) queda enterrada a una ratio 1:13.

### H-09 (P2) Validadores oficiales que se contradicen — [P]

El mismo drift es `info` y exit 0 en `lint --strict` pero FAILED y exit 1 en `ci-check --enforcement strict`. El reporte de texto de `lint` muestra 50 de 58 issues sin avisar del truncado (a diferencia de las secciones de enlaces rotos, que sí añaden «... y N más ocultos»). `doctor` declara `protocol_sync ok` pese a que plantilla y repo de `SCHEMA.md` divergen en claves (`enforcement`, enum `product.status`, `foundational_anchor_severity`) bajo la misma `schema_version: 3`. Y el límite de tamaño se aplica distinto: `lint` advierte en todas las secciones, pero `session_commit` exime a `decisions/`, `changelog/` e `handoffs/` del chequeo de bytes, así que un ADR de 25 KB pasa al cerrar y ensucia el lint después.

### H-10 (P2) Metadatos e historial sin semántica cerrada — [S] + [G]

`features/*.md` declara `version` entre 0.8.0 y 0.22.0 sin que nadie definiera si significa «introducida en» o «último contrato»; ninguno declara 0.21.0 pese a cambios de esa fase. Existen dos changelogs (raíz `CHANGELOG.md` de 53.793 B sin gobernar y `changelog/` wiki) que no coinciden: el de raíz omite 0.7.2 y mantiene `[Unreleased]` vacío tras 4 commits. No hay ningún tag Git de release contra el que verificar completitud. Detalle menor pero sintomático: `roadmap-industrial-scale.md:159` publica una cifra de latencia (`3.076829s`) de una corrida anterior distinta a la registrada en `phase22-scale/results.json:790` (`3.059839s`).

### H-11 (P2) Estilo ADR-015 sin enforcement — [P] + [G]

Cuatro patrones de H1 en `decisions/` rompen el orden del índice; ~80–102 viñetas en 23 artículos usan mayúscula tras `:` contra ADR-015 porque `normalize_bullet_colons` solo cubre una whitelist parcial y ningún lint lo verifica. Es higiene, no corrección semántica, pero ilustra el patrón general: regla en prosa sin regla mecánica = regla incumplida.

## Lo que está bien

- `lint --strict` en verde con 0 errores/warnings; 0 enlaces rotos, 0 huérfanos, 0 desync de índices jerárquicos (6/6 secciones verificadas enlace a enlace).
- 70/70 artículos con backlink final correcto y `summary` válido; distribución de tamaños sana (mediana 3,3 KB) salvo el hub del roadmap.
- `src/brain79/**/*.py` gobernado al 100% y `drift.lock` válido: el mecanismo de drift detectó correctamente el riesgo de `README.md`.
- `schema_version: 3` de la wiki coincide con `CURRENT_SCHEMA_VERSION = 3` del código de `main` (el aviso de upgrade a v4 que muestra `orient` en el worktree actual no aplica a `main`).
- `orient` sin tarea: 13% del presupuesto, 97,3% de ahorro frente a la wiki completa. La señal determinista por path acierta el gobernante en consultas con paths.
- Contenido de `README.md` y `llms.txt` en `main` alineado con v0.22.0 (el problema es de gobernanza del cambio, no de contenido).

## Plan de mejora

### (a) Producto brain79: mecanismos que faltan

| Pri | Acción | Verificación |
|---|---|---|
| P0 | Regla `append_only_distillation_scar` en `lint` (y bloqueo en `session_commit`/`write`) para párrafos `SPEC-*`, `Phase * closure/fix/Stage` y `digests? restamped` en `product/`, `architecture/`, `features/` y `decisions/`; anti-eco que rechace substrings de diagnóstico interno (`added public symbol '`, `changed public signature for '`, `has unresolved drift targeting`) | fixture con cicatriz falla `lint --strict`; escritura con eco rechazada; wiki purgada en verde |
| P0 | Gate mismo-estado: unificar la severidad del drift entre `lint --strict` y `ci-check --enforcement strict` (mismo exit ante el mismo hecho) y exigir ambos en CI de `main` junto a `test_specs_governance.py` y el golden blueprint | reproducir un commit tipo `15f6185` en fixture y comprobar fallo en ambas superficies |
| P1 | Guard C con presencia: al detectar símbolo público nuevo/cambiado `S(p1, p2)`, el mensaje de error debe traer la firma real y `session_commit` debe exigir que el artículo destino la contenga en una sección o tabla | test negativo con texto genérico falla; test con `def f(a, b)` documentada pasa; métrica de firmas H-06 sube |
| P1 | Prohibición de `applies_to` en `type: decision` (con vía de migración para wikis existentes) y de wildcards inter-sección en `roadmap*.md`; aviso `near_byte_ceiling` al 85% de `MAX_ARTICLE_BYTES` | lint falla si un ADR declara `applies_to`; alerta temprana sobre el roadmap actual |
| P1 | Acotar la expansión 1-hop: deduplicar contra seleccionados, ponderar por relevancia en vez de `50.0` fijo, contar su tamaño dentro del presupuesto y hacer que `top_n`/`--max-articles` acote de verdad (o corregir el help si signal 1 es unbounded por diseño) | regresión con las 13 tareas de esta auditoría: `chars <= 64.000`, conteo de artículos ≤ tope salvo path-binding explícito, sin ADRs de grafo ajenos |
| P1 | `coverage_exclude` en `SCHEMA.md` (fixtures vendoreados y sub-repos con `.brain-79` anidado) aplicado igual en `lint` y en `stats`, para que ambas métricas coincidan | 55 ítems → 4 reales; `coverage_pct` coherente entre superficies |
| P1 | Paridad plantilla/repo en `doctor`: comparar claves y enums de `SCHEMA.md` contra `templates/SCHEMA.md` y degradar `protocol_sync` si divergen bajo igual `schema_version` | wiki actual con claves divergentes genera warning; sincronizada, `ok` |
| P2 | Reporte de `lint` sin truncado silencioso: línea «+N more» también para issues organizacionales (como ya hacen enlaces rotos) y/o flag de salida completa | salida texto y JSON coinciden en conteo |
| P2 | Unificar el chequeo de tamaño entre `lint` y `session_commit` (mismas exenciones o exenciones declaradas en un solo sitio) | un ADR sobre el techo se comporta igual al escribir y al lintar |
| P2 | Higiene de salida: cadenas de usuario de `context` en inglés, orden monótono por score, lint de sentence-case tras dos puntos o normalización completa en escritura, docstring de `doctor.py` a 9-point | tests de snapshot de salida; grep de reglas legacy en docs = 0 |

### (b) Contenido de esta wiki y de este repo

| Pri | Acción | Verificación |
|---|---|---|
| P0 | Cerrar el rojo de `main`: o bien ADR nuevo que adopte `spec_schema: 2`/`specs/evidence/` y actualice ADR-019 y sus tests, o bien convertir el spec y su evidencia al contrato vigente; restampar vía `session_commit` los gobernantes de `README.md` | `ci-check` exit 0; `test_specs_governance` y golden blueprint en verde |
| P0 | Purgar las 65 cicatrices integrando el hecho sustantivo en las secciones `##` correspondientes y borrando la nota de proceso; de paso, liberar el headroom del roadmap | regex de H-01 = 0 coincidencias; `roadmap-industrial-scale.md` < 17.400 B |
| P1 | Compactar `roadmap-industrial-scale.md`: fases cerradas a tabla de punteros a `changelog/`, retirar `.brain-79/features/*.md` de su `applies_to` | el archivo deja de ser hub de ripple y de cola de capacidad |
| P1 | Sincronizar `ARCHITECTURE.md` y `USER_GUIDE.md` con v0.22.0 (27 CLI, `drift.lock`, jerarquía de índices, mapa de 52 módulos, 9 checks, backlink inglés) o des-gobernarlos declarando su reemplazo | paridad verificable por grep de las cadenas legacy de H-05 |
| P1 | Documentar de verdad las capacidades de fase 22 en el manual de feature dueño de cada módulo y las firmas/constantes de nivel superior (`MAX_ARTICLE_BYTES`, `MAX_ORIENT_INLINE_CHARS`, `rank_context_articles`, `commit_session`, `BoundedFifoDict`, `content_hash_cache`) | muestreo AST: firmas documentadas ≥ 50% en módulos top |
| P1 | Gobernar `src/brain79/templates/*.md`, `llms.txt` y decidir el destino de `CHANGELOG.md` raíz (gobernarlo o fusionarlo con `changelog/`) | aparecen en `drift.lock`; un solo changelog canónico |
| P2 | Poblar `supersedes:` (017→013, 020→001, 023→012, 024→008) y marcar superseded lo reemplazado; corregir los conteos 24/26 y la cifra de latencia del roadmap; definir la semántica de `feature.version` y refrescar los 7 `last_updated` vencidos | checklist de frontmatter en verde; un solo conteo de CLI en todo el corpus |

### (c) Proceso generador gradual: reglas para su prompt de destilación

1. **Síntesis en sitio o rechazo**: prohibido añadir notas `SPEC-*`/`Stage *`/`Phase * closure`/`digests restamped` al final de un artículo. Todo cambio se integra en la sección `##` que ya existe y la frase superada se borra; en umbrellas, el delta de bytes neto debe tender a cero.
2. **Nunca pegar salida de herramientas**: el texto de un error del validador no entra en el cuerpo de un artículo; se traduce a prosa evergreen o no se escribe.
3. **Capas estrictas**: `decisions/` no declara `applies_to` (conecta por `related:`); ningún `roadmap*.md` gobierna wildcards de otras secciones; los umbrellas gobiernan fronteras, no literales de cada módulo.
4. **Guard C es documentación, no un toque**: si cambia una firma pública, se escribe `def nombre(p1, p2) -> R` con parámetros en el manual gobernante.
5. **Cierre verde o no cierre**: una fase no se da por cerrada con `lint`, `ci-check` o la batería de gobernanza en rojo; el commit que toca documentación toca la wiki en el mismo `session_commit`, sin excepciones por «solo es un README».
6. **Metadatos en el mismo commit**: `last_updated` y, si aplica, `version` se refrescan siempre que el cuerpo cambia; una cicatriz fechada con `last_updated` anterior es un defecto de cierre.

## Decisiones abiertas para el usuario

1. **Contrato de specs**: ¿se enmienda ADR-019 para adoptar `spec_schema: 2` y `specs/evidence/` (con su test), o se convierte el spec de handoffs al contrato `R-X.Y` vigente? De esto depende cerrar H-02.
2. **`applies_to` en ADRs**: ¿prohibición dura en el schema (con migración de wikis existentes) o excepción explícita documentada para ADR-010..013? H-04 supone salir de la contradicción; la forma es decisión de producto.
3. **Semántica de `top_n`**: ¿tope duro también para signal 1 y para la expansión, o unbounded por diseño con help corregido? H-07 muestra que hoy el help promete un tope inexistente.
4. **`feature.version`**: ¿`introduced_in` inmutable o versión del último contrato? Sin definición, H-10 se repite en cada destilación.
5. **Docs raíz**: ¿sincronizar `ARCHITECTURE.md`/`USER_GUIDE.md` con la wiki o des-gobernarlos como históricos y declararlos no canónicos? Mantenerlos gobernados y congelados es la única opción mala.

## Secuencia sugerida

1. Decidir (1) y cerrar el rojo de `main` — es el único hallazgo que rompe CI hoy.
2. Purgar cicatrices y compactar el roadmap en el mismo movimiento que se añade la regla de lint (la regla sola bloquearía cierres legítimos hasta purgar; la purga sola reincide en la siguiente fase).
3. Mecanismos de producto: anti-eco, Guard C con presencia, paridad de `doctor`, `coverage_exclude`.
4. Recuperación: acotar expansión y presupuesto, con el set de 13 tareas de esta auditoría como regresión.
5. Higiene: supersesiones, docs raíz, changelogs, estilo.

## Anexo: discrepancias entre auditorías y cómo se adjudicaron

| Discrepancia | Adjudicación |
|---|---|
| Cicatrices 52/15 (previo) vs 65/19 (réplicas) | Se adopta 65/19: ambas réplicas usaron regex explícita y más ancha (incluye `restamped by` sin ancla de inicio) y el coordinador la reprodujo sobre `main`. La distribución por artículo coincide con el previo; la diferencia es de cobertura del patrón, no de criterio |
| Firmas 7,2% (previo y DeepSeek) vs 6,7% (SubQ) | Métodos distintos: 18/249 sobre todas las públicas vs 6/90 sobre las mencionadas con ventana de 300 caracteres. Se reporta el rango; la conclusión (muy por debajo del estándar propio) es idéntica |
| F-06 «solo cicatrices» (previo y SubQ) vs «sí descritas» (DeepSeek) | Ambas: hay resumen en `roadmap`/`current-state`, pero no prosa canónica en el manual de feature dueño. Hallazgo matizado, no refutado |
| Suite completa: 5 fallos (solo SubQ ejecutó `pytest -q`) | Se aceptan 4 deterministas (todos del commit `15f6185`) y se descarta SLA-1 como evidencia contra `main` por depender del entorno sin FTS5; DeepSeek confirmó por su cuenta 2 de los 4 con su batería de gobernanza |
| `orient.py` gobernado por 5 (DeepSeek) o 6 (SubQ) artículos | Depende de contar o no el artículo archivado `defect-backlog.md`, fuera de `drift.lock`: se reporta el rango |
| Viñetas tras dos puntos: 80 (SubQ) vs 102 (DeepSeek) | Regex distintas (etiqueta simple vs patrón general); se reporta el rango 80–102 en 23 artículos |
| «Orient footprint 8.394 chars» del informe previo | Era el caso sin tarea; con tarea el consumo es 84–100%. El previo no midió recuperación con tarea |
| Orden de scores y español en `context` (solo SubQ) | Verificado por el coordinador en `context.py:682,699` para las cadenas; se conserva como hallazgo menor P2 |

## Fuentes

- Informe previo: `~/.gemini/antigravity-cli/brain/39d58ecd-1ebd-4718-ba2e-cb870e00a340/wiki_quality_audit_main.md`
- Réplica DeepSeek: `/tmp/wiki-audit/deepseek-v4.1-flash.md` (dispatch `ctx_89da15993552`)
- Réplica SubQ: `/tmp/wiki-audit/subq-savant-1.4-free.md` (dispatch `ctx_c03582987dd2`)
- Script de recuento de cicatrices del coordinador: patrón `^(SPEC-[0-9A-Za-z]+|Phase \d+ (closure|fix-|S\d|Stage|distillation))|digests? restamped` sobre `.brain-79/{product,architecture,features,decisions,topics}/*.md` de `main` → 65 líneas, 19 artículos.
