# Sprint 2 — guía de etiquetado

## Unidad

Etiquetar intervenciones completas, no segmentos Whisper individuales.

Cada intervención debe registrar:

- session_id
- utterance_id
- t0_ms
- t1_ms
- texto de la intervención
- etiqueta de pregunta: Q_INFO, Q_CHECK, Q_RHET o NO_QUESTION
- AMBIGUOUS cuando la decisión no pueda hacerse con confianza.

## Preguntas

- Q_INFO: pregunta informativa.
- Q_CHECK: pregunta de comprobación/verificación.
- Q_RHET: pregunta retórica.
- NO_QUESTION: no es pregunta.
- AMBIGUOUS: caso que no puede clasificarse de forma fiable.

Los casos ambiguos no deben ocultarse ni convertirse artificialmente en positivos o negativos.

## Separación

Las sesiones deben conservarse como unidades separadas durante desarrollo y prueba.

No hacer un split aleatorio de segmentos de una misma sesión entre desarrollo y test.

## Referencia temporal

Cuando exista audio/video reproducible, registrar el final real de la pregunta.

Si no existe audio de referencia, el final temporal del último segmento comprometido puede utilizarse como PROXY, pero debe quedar marcado explícitamente como proxy.
