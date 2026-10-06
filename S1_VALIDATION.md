# Sprint 1 — Estado de validación

## Estado actual

**FUNCTIONAL / VALIDATION PARTIAL**

No se declara **FULLY VALIDATED** todavía.

La implementación funcional está probada. Faltan evidencias instrumentales de una sesión de cierre para los criterios de rendimiento y observación.

## Evidencia ya confirmada

| Criterio | Estado |
|---|---|
| whisper-stream inicia | OK |
| SDL2 | OK |
| Vulkan | OK |
| AMD Radeon RX 6600 XT detectada | OK |
| ggml-large-v3-turbo | OK |
| Captura de audio | OK |
| Micrófono #5 validado | OK |
| Transcripción real | OK |
| Runner Sprint 1 | OK |
| Persistencia de transcript | OK |
| Integridad de timestamps | OK |
| Parser y agregación de métricas | 5 tests esperados |
| Corrección de NUL real | OK |
| Reconciliación de fronteras | OK |
| Evidencia de crash/reinicio en logs revisados | No encontrada |
| Intervalos de hipótesis históricos | 21 hipótesis / 20 intervalos |

## Evidencia que falta para FULLY VALIDATED

| Criterio | Estado |
|---|---|
| Sesión final de ~30 min | PENDIENTE |
| Revisión manual de ~5 min | PENDIENTE |
| CPU máxima instrumental | INSTRUMENTADA; falta sesión |
| VRAM dedicada máxima instrumental | INSTRUMENTADA; falta sesión |
| Cinco referencias de latencia | PENDIENTE |
| Mediana de latencia | PENDIENTE |
| Peor caso de latencia | PENDIENTE |
| Cierre final de métricas | PENDIENTE |

## Instrumentación añadida

Cada nueva sesión del runner genera:

- session_meta.json
- resource_usage.csv
- raw_stdout.log
- transcript_live.txt
- live_debug.log

resource_usage.csv mide, cuando Windows expone el contador:

- CPU del proceso whisper-stream;
- memoria residente del proceso;
- memoria dedicada de GPU.

No se rellenan métricas ausentes.

## Latencia

El timestamp de transcript_live.txt es t_llegada.

No se debe llamar t_hablado.

La validación final requiere cinco referencias independientes. Para cada referencia:

1. registrar un instante de referencia inmediatamente antes de pronunciar una frase;
2. pronunciar una frase inequívoca;
3. localizar el primer bloque correspondiente que llegue al transcript;
4. calcular t_llegada - t_referencia;
5. documentar que el resultado es una estimación de latencia de referencia, no una medición acústica exacta del inicio de voz.

Si se requiere una medición acústica estricta de boca→log, deberá añadirse posteriormente un capturador independiente de onset de audio.

## Prueba final requerida

Usar el dispositivo realmente validado en la máquina:

#5 Micrófono (Logi USB Headset)

Ejecutar una sesión de aproximadamente 30 minutos con audio real o una reproducción controlada equivalente.

Después:

1. ejecutar metricas_s1.py sobre la sesión;
2. revisar resource_usage.csv;
3. revisar aproximadamente 5 minutos consecutivos de transcript_live.txt;
4. registrar cinco referencias de latencia;
5. completar el veredicto.

## Regla de cierre

Sólo cuando todos los criterios obligatorios tengan evidencia suficiente:

**Sprint 1 = FULLY VALIDATED**

Hasta entonces:

**Sprint 1 = FUNCTIONAL / VALIDATION PARTIAL**
