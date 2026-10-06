# Sprint 1 — Fuente de texto en vivo, medida

## Alcance

Sprint 1 mide el flujo existente:

Audio de clase -> CABLE Output #2 -> whisper-stream -> whisper-word-timing -> texto.

No se modifica el motor STT ni se implementan funciones de Sprint 2 o posteriores.

## Qué hace el código

- Reutiliza `transcribir.py`, el wrapper existente del repositorio.
- Mantiene los parámetros STT actuales:
  - `--step 1000`
  - `--length 8000`
  - `--keep 1000`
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
git checkout sprint-1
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
  --capture-device 2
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

## Sin filtro vs. con filtro

El transcript de Sprint 1 usa el filtro/reconciliación existente en `transcribir.py`.

Si se necesita una comparación contra una ejecución sin filtro, debe realizarse como una medición adicional y documentarse; no se modifica el motor STT para conseguirla.

## Criterio de validación

La implementación del Worker queda preparada cuando existen el runner, la documentación y la plantilla/métrica automática.

Sprint 1 **no se considera validado** hasta que el usuario ejecute la sesión real y entregue las evidencias.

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
