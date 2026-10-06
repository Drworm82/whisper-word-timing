#!/usr/bin/env python3
"""Calculate automatic Sprint 1 metrics from transcript_live.txt."""

from __future__ import annotations

import argparse
import json
import re

SPLIT_TIMESTAMP_PREFIX_RE = re.compile(
    r"^\[(?P<prefix>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3})$"
)
SPLIT_TIMESTAMP_SUFFIX_RE = re.compile(
    r"^(?P<offset>[+-]\d{2}:\d{2})\]\s*(?P<text>.*)$"
)
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median
import csv

TIMESTAMP_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s*(?P<text>.*)$"
)
GRACIAS_RE = re.compile(r"\bgracias\b", re.IGNORECASE)


def _normalize_split_timestamp_lines(lines: list[str]) -> list[str]:
    """Join only the known two-line ISO-8601 timestamp form."""
    normalized: list[str] = []
    index = 0
    while index < len(lines):
        current = lines[index].replace("\x00", "").strip()
        if index + 1 < len(lines) and SPLIT_TIMESTAMP_PREFIX_RE.fullmatch(current):
            following = lines[index + 1].replace("\x00", "").strip()
            suffix = SPLIT_TIMESTAMP_SUFFIX_RE.fullmatch(following)
            if suffix:
                normalized.append(f"[{current[1:]}{suffix.group('offset')}] {suffix.group('text')}".rstrip())
                index += 2
                continue
        normalized.append(current)
        index += 1
    return normalized


def parse_timestamped_transcript(path: Path) -> list[tuple[datetime | None, str]]:
    """Parse non-empty transcript lines, accepting optional ISO-8601 timestamps."""
    rows: list[tuple[datetime | None, str]] = []

    lines = _normalize_split_timestamp_lines(path.read_text(encoding="utf-8").splitlines())

    for raw_line in lines:
        line = raw_line.replace("\x00", "").strip()
        if not line:
            continue

        match = TIMESTAMP_RE.match(line)
        if match:
            timestamp = datetime.fromisoformat(match.group("ts"))
            text = match.group("text").strip()
        else:
            timestamp = None
            text = line

        rows.append((timestamp, text))

    return rows



def resource_metrics(session: Path) -> tuple[float | None, float | None, int]:
    path = session / "resource_usage.csv"
    if not path.is_file():
        return None, None, 0

    cpu_values: list[float] = []
    gpu_values: list[float] = []
    rows = 0
    with path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            rows += 1
            try:
                if row.get("cpu_percent_process_tree"):
                    cpu_values.append(float(row["cpu_percent_process_tree"]))
            except ValueError:
                pass
            try:
                if row.get("gpu_dedicated_total_mb"):
                    gpu_values.append(float(row["gpu_dedicated_total_mb"]))
            except ValueError:
                pass

    return (
        max(cpu_values) if cpu_values else None,
        max(gpu_values) if gpu_values else None,
        rows,
    )

def format_seconds(value: float | None) -> str:
    if value is None:
        return "PENDIENTE DE PRUEBA LOCAL"
    return f"{value:.3f} s"


def format_number(value: float | None, unit: str) -> str:
    if value is None:
        return "PENDIENTE DE PRUEBA LOCAL"
    return f"{value:.2f} {unit}"


def timestamp_rows(rows: list[tuple[datetime | None, str]]) -> list[tuple[datetime, str]]:
    return [(timestamp, text) for timestamp, text in rows if timestamp is not None]


def main() -> int:
    parser = argparse.ArgumentParser(description="Sprint 1 automatic metrics.")
    parser.add_argument("session_dir", type=Path)
    args = parser.parse_args()

    session = args.session_dir
    transcript = session / "transcript_live.txt"
    if not transcript.is_file():
        raise SystemExit(f"No existe: {transcript}")

    rows = parse_timestamped_transcript(transcript)
    timed_rows = timestamp_rows(rows)

    intervals = [
        (timed_rows[i][0] - timed_rows[i - 1][0]).total_seconds()
        for i in range(1, len(timed_rows))
    ]

    span: timedelta | None = None
    if len(timed_rows) >= 2:
        span = timed_rows[-1][0] - timed_rows[0][0]

    gracias = sum(len(GRACIAS_RE.findall(text)) for _, text in rows)
    max_cpu, max_gpu, resource_samples = resource_metrics(session)
    metadata = {}
    metadata_path = session / "session_meta.json"
    if metadata_path.is_file():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            metadata = {}
    capture_device = metadata.get("capture_device", "PENDIENTE")
    return_code = metadata.get("return_code", "PENDIENTE")
    parameters = metadata.get("parameters", {})
    mode = parameters.get("mode", "normal")
    step_ms = parameters.get("step_ms")
    length_ms = parameters.get("length_ms")
    keep_ms = parameters.get("keep_ms")
    vad_threshold = parameters.get("vad_threshold")
    if mode == "vad":
        configuration = f"--step {step_ms} --length {length_ms} --vad-thold {vad_threshold} -nf -c {capture_device} -l es -t 4"
    else:
        configuration = f"--step {step_ms} --length {length_ms} --keep {keep_ms} -nf -c {capture_device} -l es -t 4"

    first_timestamp = timed_rows[0][0] if timed_rows else None
    last_timestamp = timed_rows[-1][0] if timed_rows else None
    timestamp_count = len(timed_rows)

    date_value = first_timestamp.isoformat() if first_timestamp else ""

    content = f"""# Sprint 1 — Métricas

## Sesión
- Fecha: {date_value}
- Duración: {format_seconds(span.total_seconds() if span else None)}
- Fuente: dispositivo #{capture_device}
- Modelo: ggml-large-v3-turbo.bin
- Modo STT: {mode}\n- Configuración: {configuration}
- Backend: Vulkan

## Continuidad
- Código de salida del wrapper: {return_code}
- Crashes: PENDIENTE DE REVISIÓN DE LOG
- Reinicios manuales: PENDIENTE DE PRUEBA LOCAL
- Número de bloques: {len(rows)}
- Bloques con timestamp ISO-8601: {timestamp_count}
- Intervalos medibles: {len(intervals)}
- Intervalo medio: {format_seconds(mean(intervals) if intervals else None)}
- Intervalo máximo: {format_seconds(max(intervals) if intervals else None)}
- Span entre primer y último bloque con timestamp: {format_seconds(span.total_seconds() if span else None)}
- Primer timestamp disponible: {first_timestamp.isoformat() if first_timestamp else "PENDIENTE"}
- Último timestamp disponible: {last_timestamp.isoformat() if last_timestamp else "PENDIENTE"}

## Latencia boca → log
- Método: 5 frases de referencia con tiempo conocido
- Referencias utilizadas: PENDIENTE DE PRUEBA LOCAL
- Mediana: PENDIENTE DE PRUEBA LOCAL
- Peor caso: PENDIENTE DE PRUEBA LOCAL
- Nota: los timestamps existentes representan llegada al pipeline/log, no el instante de habla.

## Cascadas / repeticiones
- Sin filtro: PENDIENTE DE REVISIÓN MANUAL
- Con filtro: {gracias} ocurrencias de "gracias" detectadas en los bloques parseados (case-insensitive)
- Observaciones: PENDIENTE DE REVISIÓN MANUAL\n- Nota VAD: `transcript_live.txt` contiene texto incremental después de deduplicar snapshots solapados.

## Recursos
- GPU dedicada total máxima reportada: {format_number(max_gpu, "MB")}
- Muestras de recursos: {resource_samples}
- CPU máxima del árbol de procesos: {format_number(max_cpu, "%")}

## Revisión manual
- Duración revisada: PENDIENTE DE PRUEBA LOCAL
- Preguntas detectadas correctamente: PENDIENTE DE PRUEBA LOCAL
- Preguntas problemáticas: PENDIENTE DE PRUEBA LOCAL
- Errores relevantes: PENDIENTE DE PRUEBA LOCAL

## Veredicto
- PENDIENTE DE VALIDACIÓN LOCAL

## Observaciones
- El parser acepta líneas con timestamp ISO-8601 opcional; el transcript real puede contener una mezcla de líneas timestamped y no timestamped.
- Los intervalos y el span sólo se calculan entre timestamps realmente presentes. No se infieren timestamps para líneas que no los contienen.
- El conteo de bloques usa las líneas no vacías del transcript tal como fueron almacenadas; no fabrica delimitadores.
- El texto se lee como UTF-8. Si PowerShell muestra "Ã³" u otros mojibake, ese efecto debe comprobarse fuera del parser antes de modificar los datos.
"""

    output = session / "s1_metricas.md"
    output.write_text(content, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
