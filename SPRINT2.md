# Sprint 2 — ejecución

## Estado actual

**NO DONE / DATA INSUFFICIENT**

Se creó la infraestructura offline sobre la base 802f6c758a7333aa3ff4abd90d8166c8d146d768, pero el repositorio no contiene el corpus real ni la sesión sessions\20261006_144142.

La implementación no debe considerarse validada hasta disponer de sesiones reales y etiquetas manuales. La sesión local `20261006_144142` ya sirve como corpus de desarrollo cuando sus artefactos se encuentran disponibles localmente, pero sus resultados no se convierten en métricas finales sin etiquetado.

## Base

- Repositorio: Drworm82/whisper-word-timing
- Branch: sprint2/utterance-question-detector
- Base: 802f6c758a7333aa3ff4abd90d8166c8d146d768
- Sprint 1: preservado; no se modifica su flujo.

## Puerta de datos

En el repositorio no se encontraron:

- sessions\20261006_144142
- transcript_live.txt
- archivos de audio/video asociados
- corpus etiquetado de preguntas/intervenciones

Por lo tanto, todavía no se pueden afirmar:

- número real de sesiones;
- número real de intervenciones;
- número real de preguntas;
- mejor valor de G;
- precision/recall/F1 sobre datos reales;
- cortes/fusiones observados sobre un corpus real;
- latencia medida o proxy sobre referencias reales.

No se fabrican estos resultados.

## Infraestructura implementada

- agrupamiento offline de segmentos comprometidos;
- candidatos G = 0.8, 1.0, 1.5, 2.0 y 3.0 s;
- R1: presencia de ¿ o ?;
- R2: inicio con interrogativo mediante heurística léxica conservadora; el `que` inicial sin puntuación se excluye por su alta ambigüedad.
- evaluación independiente de R1 y R2;
- evaluación R1 OR R2;
- métricas precision, recall, F1, FP y FN;
- métricas de delimitación de utterances;
- cálculo de trigger = fin del último segmento + G;
- soporte de latencia con referencia externa o proxy;
- tests unitarios específicos.

## Fuera de alcance

No se implementó:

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
- filtros específicos para ocultar Gracias.

## Próximo bloqueo

Para continuar con la evaluación real hacen falta sesiones reales accesibles al Worker y un procedimiento reproducible de etiquetado.

El corpus debe mantenerse separado por sesión y no debe hacerse un split aleatorio de segmentos de una misma sesión.
