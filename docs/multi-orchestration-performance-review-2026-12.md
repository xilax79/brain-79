# Revisión de rendimiento de la multiorquestación autónoma (E1–E4)

- **Fecha**: 2026-12-22.
- **Alcance**: primeras cuatro etapas del plan de mejora de la wiki (`docs/wiki-quality-audit-2026-12.md`), ejecutadas por multiorquestación autónoma metacoordinador → subcoordinador por etapa → spec79 + squad79, con puerta meta por etapa.
- **Veredicto corto**: la calidad del proceso funciona — las puertas atraparon errores reales que un proceso más liviano habría mergeado — pero es lento por rondas seriales de modelos. El costo en USD es irrelevante (4,90 en ~17 h); el recurso escaso es el tiempo de reloj, gastado en convergencia adversarial, no en cómputo.

## Datos medidos por etapa

| Etapa | Duración de reloj | Sesiones Pi | Costo USD | Tokens in/out | Resultado |
|---|---|---|---|---|---|
| E1 — contrato de specs | ~3 h 33 m (17:56:17Z → 21:29:15Z, incluye fix + re-revisión) | 18 | 1,1526 | 3,36M / 1,31M | Mergeado `7638ff3` + fix `f4ab5f6`; APPROVED-PARTIAL con deuda AC-10/AC-11 registrada |
| E2 — cicatrices + roadmap | ~3 h 04 m (21:29:27Z → 00:33:31Z) | 10 | 0,7050 | 2,91M / 0,68M | Mergeado `8c700af`; APPROVED |
| E3 — mecanismos de gobernanza | ~7 h 12 m (00:33:52Z → 07:46:03Z) | 55 | 2,1227 | 6,51M / 2,17M | Mergeado `f676b18`; APPROVED tras 4 slices |
| E4 — recuperación acotada | ~3 h 17 m (07:46:33Z → 11:03:15Z) | 14 | 0,9223 | 2,85M / 1,13M | Mergeado `8a52d49`; APPROVED |
| **Total E1–E4** | **~17 h 07 m** | **97** | **4,9026** | **15,6M / 5,3M** | 4/6 etapas cerradas |

Notas de medición: duraciones de sesión Pi de inicio de subcoordinador a veredicto meta; costos = suma de `usage.cost.total` sobre todas las sesiones de la etapa (SubQ free aporta USD 0). La suite completa tarda ~4 min por corrida; el cómputo determinista es despreciable frente a la latencia de modelos.

## Dónde se va el tiempo

Estimación por fase según timestamps de sesiones, commits y gate logs:

- **Fase spec79 (mayor cuello, ~40 % del tiempo total)**: E1 consumió 14 rondas de ledger; E2 saturó pass 1 en ambos revisores y repitió tras reset; E3 tuvo pass 1 saturado, reset saturado, pass 2 CHANGES, confirmatory y **seis enmiendas** posteriores. Cada ronda re-lee contrato y repo (200–450k tokens de entrada por sesión revisora).
- **Fase squad79**: E3 acumuló ciclos de verificadores 5+4+3+2 por slice; cada ciclo serializa implementer → 2 verificadores → coordinator gates. QA re-corrido tras fixes completos suma otra pareja de sesiones por ciclo en los casos con re-check.
- **Puerta meta**: relativamente barata (E4: ~25 min; el fix de E1 completo: 8 min de run) y de alto valor (detectó el major de locators de ADR-026). No es cuello de botella.
- **Cold-start de workers**: cada sesión nueva re-orienta y re-lee el contexto. Con 97 sesiones en 4 etapas, el re-read acumulado es horas de latencia de modelo.

## Cuellos de botella: modelo vs proceso

### Fallos atribuibles al modelo

- **DeepSeek satura pass 1 sistemáticamente** (10/10 créditos en E1, E2 y E3) con demandas que exceden el contrato mecánico: exigió un AC por C-item en E1, imposible dentro del cap de 160 líneas con 55 C-items; sus hallazgos tardíos son micro-textuales (espaciado en shell, una palabra sin verificar). Savant, en contraste, fue preciso y arreglable desde la primera ronda en las cuatro etapas.
- **El subcoordinador E1** emitió una corrección mecánicamente imposible (stamp verificado rechazado por el ripple gate), aterrizó S1 en dos commits contra su propio spec same-call, y registró procedencia retroactivamente.
- **E4 colapsó cuatro slices en un candidato** con un único par verifier/QA, debilitando los gates por etapa (costo visible: `smoke-ref-s4.log` inválido como evidencia REF).
- **Flakes de latencia SLA** en E2/E3 bajo carga concurrente (4 workers + smoke del coordinador en paralelo), que quemaron reintentos de QA.

### Fallos atribuibles al proceso

- **Restricciones no simuladas antes de la revisión**: el spec de E1 pineó byte-identity contra el ripple gate sin simularlo; explotó a mitad de squad y costó una enmienda completa. `smoke.sh` fuera del surface autorizado se descubrió en E2/E3 por revisores, no por un chequeo previo. El protocolo priced obliga a gastar budget de revisores LLM para detectar lo que un chequeo mecánico detecta en segundos.
- **El protocolo de saturación recicla en vez de dividir**: tras dos saturaciones, el reset re-paga la lectura completa del contrato en lugar de partir el spec.
- **Edge cases descubiertos por ronda**: los patrones que quemaron ciclos de verificadores (extracción de vars anotadas, preservación byte-exacta de `related:` en migración, force-skip) eran enumerables en el plan G0 del implementer, pero no existía checklist.
- **La secuenciación estricta serializa todo** (spec → freeze → implementer → verificadores → fix → QA): es la regla correcta para no invalidar QA, pero multiplica la latencia cuando cada fase tiene varias rondas internas. El problema no es la secuenciación sino el número de rondas dentro de cada fase.

### Lo que el proceso hizo bien (no tocar)

- La batería congelada (lint/ci-check/validadores/suite completa) se re-corre en cada gate y nunca mintió: todo merge quedó en exit 0 verificado por el metacoordinador.
- La revisión meta atrapó un major real en E1 (locators +1) y adjudicó correctamente la observación de presupuesto en E4 (bytes vs caracteres) sin frenar la etapa.
- La duplicación de revisores/QA en los gates decisivos (verificadores, QA final, meta) no dejó pasar defectos de comportamiento; los escapes fueron solo de registro/evidencia (minors).

## Cambios propuestos (aplican desde E6; E5 sigue en vuelo con la mecánica actual)

1. **Preflight mecánico obligatorio antes de despachar revisores**: counts de líneas/chars del contrato, validador sobre el spec y fixtures, `bash -n` sobre los segmentos shell de los Test ref, y simulación del camino de confinamiento/ripple que el spec authoriza (umbrella edits confinados escritos antes de implementar, no descubiertos después). El preflight se registra en el dossier; un revisor no se despacha con preflight en rojo.
2. **DeepSeek entra en pass 2, no en pass 1**: pass 1 queda con un solo revisor (Savant, precisión histórica demostrada); DeepSeek se suma en pass 2, confirmatory, rondas de enmienda y en toda meta-revisión. La duplicación se preserva en los gates donde atrapó valor real y se corta donde satura sin aportar.
3. **Split gatillo por tamaño**: un spec con >40 C-items o >120 líneas de contrato se divide en dos specs *antes* de la primera revisión, con `depends_on`, en vez de descubrirlo tras saturaciones.
4. **Timebox de rondas**: máximo 2 ciclos de spec por etapa; segunda saturación = decisión de split inmediata (sin reset que re-pague lectura completa). Enmiendas: máximo 2 por etapa, cada una con root cause registrado («por qué esto no estaba en el spec original»).
5. **Checklist de edge cases en G0 de squad**: el plan del implementer debe enumerar explícitamente los patrones ya quemados en E1–E4 (vars anotadas/planas, renames, preservación byte-exacta de campos no tocados, force-skip, paths con prefijo `.brain-79/`, mismo-`session_commit`) con su test por patrón. Objetivo: ciclos de verificador de 5 a ≤2.
6. **QA acotado por delta en ciclos de fix**: cuando un fix toca solo docs/tests de prosa, el QA re-corrido verifica solo los ACs nombrados en el dispatch del fix; el universo completo se re-verifica únicamente sobre el candidato final. Los gates de smoke del coordinador no corren concurrentes con workers (flakes de carga).

## Cómo medir si funcionó (comparar E6 contra línea base E1–E4)

- Rondas de ledger de spec y cantidad de enmiendas por etapa (base: E1 14 rondas/1 enmienda, E2 saturación+reset/enmienda, E3 saturación+reset/6 enmiendas).
- Ciclos de verificadores por slice (base E3: 5/4/3/2).
- Duración de reloj y sesiones por etapa (base: 3h04m–7h12m, 10–55 sesiones).
- Costo USD (base: 0,71–2,12 por etapa) — secundario: el tiempo manda.
- Defectos escapados a puerta meta (base: 1 major E1, 0 en E2–E4): la aceleración no debe comprar velocidad con escapes.

## Decisión registrada

El propietario aprobó aplicar los cambios 1–6 **antes de lanzar E6** y re-evaluar con esta misma medición al completarla. E5, ya en vuelo, no se toca a mitad de camino. Las reglas vigentes para E6 quedan escritas en `docs/wiki-quality-plan-implementation.md` (sección de aceleración).

## Evaluación E6 (2026-12-22, con reglas nuevas aplicadas)

E6 cerró con doble PASS meta. Comparación contra la línea base E1–E4:

| Métrica | Norma E1–E4 | E6 | Lectura |
|---|---|---|---|
| Rondas de ledger de spec | 14 (E1), saturación+reset (E2/E3), 27 filas (E4) | **3** | El preflight mecánico + pass 1 mono-revisor eliminó el ciclo saturación-reset |
| Enmiendas de spec | 1 / 1 / 6 / 2 | **0** | La simulación de ripple previa funcionó: cero sorpresas de confinamiento |
| Ciclos de verificadores por slice | 5/4/3/2 (E3) | **1/1/1 + 1 delta** | La checklist G0 de edge cases rindió |
| Duración de construcción | 3h04m–7h12m | **~2h00m** | La etapa más rápida, con el alcance completo |
| Sesiones | 10–55 | 20 (17 squad + 5 spec-rev; +2 meta) | Dentro de norma baja pese a doble QA final |
| Costo USD | 0,71–2,12 | 0,5535 (incl. meta) | El menor de las seis etapas |
| Defectos escapados a puerta meta | 1 major (E1) | **0** (1 major atrapado pre-merge en S3) | Aceleración sin escapes nuevos |

Salvedades registradas por los revisores meta: timestamps del gate log de squad internamente desordenados (integridad confirmada por orden de commits; evidencia archivada con nota), los smoke checks de E6 usan ancla de working-tree móvil (el cierre de specs del UAT puede dispararlos: re-anclar al cerrar), el ratchet de inventario `smoke_gate` no se persistió (verificación por pytest por diseño de la spec), y el implementer avanzó S2/S3 sin commitear mientras los gates estaban pendientes (el coordinador gateó cada árbol exacto antes de su commit: sin violación de orden de commits, pero los coordinadores futuros deben responder hold explícito al `[done]`). **Veredicto: mantener las reglas 1–6.**
