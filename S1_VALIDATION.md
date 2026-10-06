# Sprint 1 — Validación final

## Estado

**FULLY VALIDATED**

Sprint 1 queda cerrado para su alcance funcional: captura de audio real, transcripción en vivo, persistencia del texto, timestamp de llegada, integridad del registro y procesamiento de métricas.

## Evidencia validada

| Criterio | Resultado |
|---|---|
| `whisper-stream` ejecuta | OK |
| SDL2 requerido por `whisper-stream` | OK |
| Backend Vulkan | OK |
| GPU detectada | AMD Radeon RX 6600 XT |
| Modelo | `ggml-large-v3-turbo.bin` |
| Captura de audio | OK |
| Micrófono directo | Dispositivo #5 validado |
| Transcripción en vivo | OK |
| Runner `run_sprint1.py` | OK |
| Persistencia `transcript_live.txt` | OK |
| Integridad de timestamps | OK |
| Parser de métricas | 4/4 tests |
| Sesión histórica procesable | OK |
| Continuidad de hipótesis | 21 hipótesis / 20 intervalos |
| Intervalo medio entre hipótesis | 7168 ms |
| Intervalo mínimo | 7063 ms |
| Intervalo máximo | 7203 ms |
| Evidencia de errores/crashes en log revisado | No encontrada |
| Detección de voz por micrófono #5 | OK |

## Integridad de timestamps

Se detectó y corrigió una condición real de escritura concurrente que podía dividir un timestamp entre líneas.

La solución establecida es:

1. `run_sprint1.py` es el único propietario de `transcript_live.txt`.
2. `transcribir.py` puede ejecutarse con `--no-transcript`.
3. El parser reconstruye únicamente el patrón conocido de timestamp dividido.
4. Se normalizan NUL reales antes del reconocimiento.
5. La regresión quedó cubierta por pruebas automatizadas.

Resultado final de la suite local:

```
4 passed
```

## Sesión real

La sesión `20261005_203508` produjo:

- 29 bloques.
- 1 timestamp ISO-8601 identificable en la sesión histórica revisada.
- 4 apariciones de «Gracias.».
- 21 hipótesis registradas en `live_debug.log`.
- 20 intervalos medidos.
- Intervalo medio: 7168 ms.
- Intervalo mínimo: 7063 ms.
- Intervalo máximo: 7203 ms.

Una segunda sesión con el micrófono #5 confirmó captura directa y transcripción de voz real.

## Alcance y limitación

El timestamp de `transcript_live.txt` es **t_llegada**, no `t_hablado`.

Por tanto, esta validación confirma la funcionalidad y la integridad del flujo de Sprint 1. No debe interpretarse como una medición científica de latencia boca→log.

CPU/VRAM máximos tampoco quedaron medidos de forma instrumental en la sesión histórica; no se inventan valores.

Estas dos métricas quedan como **observabilidad futura**, no como defecto funcional del Sprint 1.

## Fuera de alcance

No se implementó:

- detector de preguntas;
- Gemini;
- RAG;
- overlay;
- OBS;
- pipeline completo;
- nuevo motor STT;
- cambio de modelo;
- cambio de parámetros STT.

## Cierre

**Sprint 1: FULLY VALIDATED.**

La siguiente etapa puede comenzar sobre esta base sin modificar el alcance ni reabrir Sprint 1, salvo que aparezca una regresión reproducible.
