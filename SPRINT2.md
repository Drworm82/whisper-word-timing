# Sprint 2 — ejecución

## Estado actual

**EVALUATION IN PROGRESS / REAL CORPUS AVAILABLE**

La infraestructura offline está implementada y ya existen sesiones reales para desarrollo y auditoría. Sprint 2 **todavía no se declara DONE**: falta cerrar la evaluación independiente contra los criterios originales del sprint y establecer un conjunto de prueba sellado.

No se modifica el flujo de Sprint 1.

## Base

- Repositorio: Drworm82/whisper-word-timing
- Branch: sprint2/utterance-question-detector
- Base Sprint 2: 802f6c758a7333aa3ff4abd90d8166c8d146d768

## Datos reales disponibles

Se han trabajado sesiones reales, entre ellas:

- `20261006_144142` — 30 min, desarrollo/provisional gold.
- `20261007_114031` — 10 min, diagnóstico.
- `20261007_120825` — 15 min, desarrollo/provisional gold.
- `20261007_123139` — 15 min, auditoría de gaps y speaker-boundary coverage.

Los resultados de estas sesiones deben seguir considerándose de desarrollo/provisionales mientras no exista un conjunto independiente/sellado para evaluación final.

## Infraestructura implementada

- agrupamiento offline de segmentos comprometidos;
- candidatos G = 0.8, 1.0, 1.5, 2.0 y 3.0 s;
- R1: presencia de ¿ o ?;
- R2: inicio con interrogativo mediante heurística léxica conservadora;
- exclusión del `que` inicial sin puntuación por ambigüedad;
- evaluación independiente de R1 y R2;
- evaluación R1 OR R2;
- métricas precision, recall, F1, FP y FN;
- métricas de delimitación de utterances;
- cálculo de trigger = fin del último segmento + G;
- soporte de latencia con referencia externa o proxy;
- tests unitarios específicos;
- gap census descriptivo;
- blind review de gaps positivos;
- auditoría de cobertura de speaker boundaries.

## Hallazgos metodológicos registrados

La auditoría de `20261007_123139` demuestra que un cambio real de hablante puede ocurrir dentro de un único segmento de entrada. En ese caso ningún valor de G puede recuperar la frontera, porque G solamente opera sobre gaps entre segmentos disponibles.

Por tanto se mantienen separadas:

1. cobertura de cambios reales de hablante por la segmentación de entrada;
2. comportamiento de G sobre fronteras que sí existen entre segmentos.

No se modifica G a partir de esta limitación upstream y no se fabrican etiquetas de speaker-change.

## Criterio de datos

Las sesiones se mantienen separadas. No se permite un split aleatorio de segmentos de una misma sesión entre desarrollo y prueba.

Cuando existe audio/video reproducible, el final real de una pregunta debe etiquetarse con su tiempo real. Cuando no existe referencia temporal reproducible, el final del último segmento puede usarse solamente como PROXY y debe quedar marcado.

## Fuera de alcance

No se implementa en Sprint 2:

- Gemini;
- RAG;
- embeddings;
- búsqueda en notas;
- LLM;
- agentes;
- overlay;
- OBS;
- UI;
- TTS;
- diarización;
- multilingual;
- integración live;
- modificación de Whisper;
- filtros específicos para ocultar “Gracias”.

## Pendientes para DONE

1. Recuperar/verificar el spec original del Sprint 2, incluidos los criterios G0-A/G0-B/G0-C y DONE, si existen fuera del repositorio.
2. Preparar un gold independiente/sellado que no haya sido usado para seleccionar parámetros.
3. Ejecutar la evaluación final de preguntas y utterance boundaries sobre ese conjunto.
4. Medir o documentar formalmente la latencia disponible y distinguir medición real de proxy.
5. Registrar la decisión final de G y R1/R2 con evidencia.
6. Actualizar este documento a **DONE** solamente cuando todos los criterios verificables estén satisfechos.

No se declara DONE por obtener métricas provisionales ni por pruebas del contrato del evaluador.
