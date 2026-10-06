# Sprint 1 — Fuente de texto en vivo, medida

## Alcance

Sprint 1 mide el flujo existente:

Audio de clase -> CABLE Output #2 -> whisper-stream -> whisper-word-timing -> texto.

No se modifica el motor STT ni se implementan funciones de Sprint 2 o posteriores.

## Qué hace el código

- Reutiliza `transcribir.py`, el wrapper existente del repositorio.
- Mantiene los parámetros STT actuales:
  - modo VAD: `--step 0`
  - ventana: `--length 30000`
  - umbral VAD: `--vad-thold 0.6`
  - `-nf`
  - `-c` con el dispositivo indicado
  - `-l es`
  - `-t 4`
- Crea una sesión en `sessions/YYYYMMDD_HHMMSS/`.
- Conserva el `raw_stdout.log` producido por el wrapper.
- Genera `transcript_live.txt` con un timestamp de llegada por bloque.
- `metricas_s1.py` calcula número de bloques e intervalos y genera `s1_metricas.md`.

El timestamp es `t_llegada`. No representa cuándo se pronunció la frase.

## Qué tiene que hacer el usuario en su máquina

### 1. Sincronizar

Desde la copia local:

```powershell
git fetch origin
git checkout fix/sprint1-timestamp-integrity
git pull
```

### 2. Verificar dependencias

El repositorio necesita el Python disponible en la máquina y los dos artefactos existentes:

- ejecutable `whisper-stream`
- `ggml-large-v3-turbo.bin`

No se instala ni recompila Whisper como parte de Sprint 1.

### 3. Confirmar la fuente

En Windows, seleccionar la fuente correspondiente a:

```
CABLE Output #2
```

El valor por defecto del runner es `--capture-device 2`, porque coincide con la configuración actual documentada.

### 4. Ejecutar una sesión real

Ejemplo PowerShell:

```powershell
python .\run_sprint1.py `
  --whisper-stream "C:\RUTA\whisper-stream.exe" `
  --model "C:\RUTA\ggml-large-v3-turbo.bin" `
  --capture-device 2 `
  --vad
```

Mantener la sesión durante **al menos 30 minutos** con audio real de clase o una grabación reproducida mediante el flujo correspondiente.

No cerrar el proceso antes de tiempo salvo que exista un problema que se deba registrar.

Finalizar con:

```
Ctrl+C
```

### 5. Localizar evidencia

El runner mostrará la carpeta creada, por ejemplo:

```
sessions/20261005_193100/
```

Debe contener al menos:

```
raw_stdout.log
transcript_live.txt
```

### 6. Calcular métricas automáticas

```powershell
python .\metricas_s1.py .\sessions\YYYYMMDD_HHMMSS
```

Esto crea:

```
s1_metricas.md
```

Los campos que requieren observación física o juicio humano permanecen como `PENDIENTE DE PRUEBA LOCAL`.

El runner también genera `session_meta.json` y `resource_usage.csv`. En modo VAD, `transcribir.py` consume los bloques timestamped de `whisper-stream` y deduplica los snapshots solapados antes de entregarlos al transcript. El segundo contiene muestras instrumentales de CPU, memoria del proceso y memoria dedicada de GPU cuando Windows expone el contador correspondiente.

## Sesión de cierre para validación

Para cerrar Sprint 1 correctamente, ejecutar una sesión de aproximadamente 30 minutos con la fuente realmente validada en la máquina.

En la máquina utilizada durante esta validación, el micrófono físico confirmado fue:

```
#5 Micrófono (Logi USB Headset)
```

No asumir que CABLE Output #2 representa el micrófono físico.

Durante la sesión, dejar que el runner genere `resource_usage.csv`.

### Referencias de latencia

En una segunda consola, mientras la sesión continúa:

```powershell
python .\marcar_latencia_s1.py
```

Para cada una de las cinco referencias, presionar ENTER e inmediatamente pronunciar una frase inequívoca. Esperar a que aparezca la frase antes de realizar la siguiente referencia.

El archivo generado será:

```
latency_markers.csv
```

Estas referencias son estimaciones de `t_hablado` y deben documentarse como tales. No son onset acústico exacto.

## Revisión manual de aproximadamente 5 minutos

Abrir `transcript_live.txt` y revisar aproximadamente cinco minutos consecutivos.

Registrar en `s1_metricas.md`:

- preguntas que aparecen sin `?`;
- palabras interrogativas mal transcritas;
- cortes extraños;
- repeticiones;
- texto fantasma;
- pérdida de palabras;
- cambios bruscos;
- cualquier error que pueda afectar la futura detección de preguntas.

## Latencia boca → log

Sprint 1 no puede calcular esta latencia solo a partir del transcript.

Para cada una de las 5 frases de referencia:

1. registrar el instante conocido de habla;
2. localizar el bloque correspondiente en `transcript_live.txt`;
3. usar su timestamp de llegada;
4. calcular:

```
latencia = t_llegada - t_hablado
```

Reportar mediana y peor caso.

No asignar timestamps de habla al transcript.

## Recursos

Registrar desde la máquina real:

- VRAM máxima;
- CPU máxima.

No se deben inventar estos valores.

## Modo VAD y deduplicación

El modo de validación usa `whisper-stream` con ventana deslizante de 30 segundos y VAD. Whisper vuelve a procesar parte del audio anterior; por eso el wrapper no concatena cada snapshot completo. Busca el prefijo del nuevo snapshot dentro de la ventana anterior y conserva solamente la continuación nueva. Esta deduplicación es una capa del Worker, no una afirmación sobre el funcionamiento interno de Parakeet/Speechmatics.

## Sin filtro vs. con filtro

El transcript de Sprint 1 usa el filtro/reconciliación existente en `transcribir.py`.

Si se necesita una comparación contra una ejecución sin filtro, debe realizarse como una medición adicional y documentarse; no se modifica el motor STT para conseguirla.

## Criterio de validación

La implementación funcional no equivale al cierre del Sprint.

Sprint 1 sólo puede pasar a **FULLY VALIDATED** cuando exista evidencia de:

- sesión real de ~30 minutos;
- ausencia de crash/reinicio no explicado;
- revisión manual de ~5 minutos;
- CPU máxima;
- VRAM máxima disponible;
- cinco referencias de latencia;
- mediana y peor caso;
- suite automática sin regresiones.

Si falta cualquiera de estos elementos, el estado permanece **FUNCTIONAL / VALIDATION PARTIAL**.

## Fuera de alcance

- detector de preguntas;
- Gemini;
- RAG;
- pipeline completo;
- overlay;
- OBS;
- nuevo motor STT;
- cambios al modelo;
- cambios a los parámetros STT.
