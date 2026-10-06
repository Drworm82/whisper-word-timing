# Sprint 1 — Protocolo de cierre

## Estado actual

**VALIDATION PARTIAL**

No se declara FULLY VALIDATED hasta que exista evidencia de máquina para todos los criterios obligatorios.

## Criterios obligatorios

1. `whisper-stream` inicia con SDL2 y Vulkan.
2. La GPU objetivo es detectada.
3. El modelo `ggml-large-v3-turbo.bin` carga.
4. La fuente de audio seleccionada produce transcripción real.
5. `run_sprint1.py` mantiene una sesión y conserva los artefactos.
6. `transcript_live.txt` mantiene integridad de timestamps.
7. La suite automática de regresión pasa.
8. Existe una sesión real de duración suficiente, sin crash/reinicio no explicado.
9. Se revisan manualmente aproximadamente 5 minutos consecutivos del transcript.
10. Se registra CPU máxima durante la sesión.
11. Se registra VRAM dedicada máxima durante la sesión cuando el contador de Windows está disponible.
12. Se ejecutan 5 referencias de latencia con un método de referencia documentado.

## Instrumentación

El runner puede registrar recursos automáticamente en:

```
resource_usage.csv
```

Cada muestra contiene:

- timestamp;
- CPU del proceso `whisper-stream`;
- memoria residente del proceso;
- uso de memoria dedicada de GPU reportado por Windows, si está disponible.

La métrica de recursos debe salir de la sesión real. No se rellenan valores manualmente.

## Latencia

El timestamp de `transcript_live.txt` es `t_llegada`.

No se debe presentar como `t_hablado`.

Para medir una latencia de referencia se necesitan cinco eventos de habla con un instante de referencia independiente y cinco bloques identificables en el transcript:

```
latencia_i = t_llegada_i - t_hablado_i
```

Se reportan:

- cinco valores;
- mediana;
- peor caso.

Si el método sólo proporciona una aproximación del instante de habla, el resultado debe etiquetarse como **estimación**, no como medición exacta.

## Sesión de cierre

La sesión de cierre debe usar el dispositivo de audio realmente validado en la máquina.

En la máquina actual se validó previamente:

```
#5 Micrófono (Logi USB Headset)
```

El dispositivo #2 CABLE Output queda reservado para el flujo de audio de clase cuando corresponda; no se debe asumir que #2 representa el micrófono físico.

Duración objetivo: **30 minutos** de audio real o una reproducción controlada equivalente.

## Revisión manual

Revisar aproximadamente 5 minutos consecutivos y registrar:

- preguntas;
- preguntas sin signo;
- palabras interrogativas mal reconocidas;
- cortes;
- repeticiones;
- texto fantasma;
- pérdidas de palabras;
- cambios bruscos;
- errores que puedan perjudicar la futura detección de preguntas.

## Cierre

Sólo cuando los criterios 1–12 tengan evidencia suficiente se cambia el estado a:

**FULLY VALIDATED**

Si algún criterio obligatorio carece de evidencia, el estado permanece:

**FUNCTIONAL / VALIDATION PARTIAL**
