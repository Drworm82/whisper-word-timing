#!/usr/bin/env python3
"""Calculate the automatic Sprint 1 metrics from transcript_live.txt."""

from __future__ import annotations

import argparse
import re
from datetime import datetime
from pathlib import Path
from statistics import mean, median


LINE_RE = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+(?P<text>.*)$"
)


def parse_transcript(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = LINE_RE.match(line)
        if not match:
            continue
        try:
            timestamp = datetime.fromisoformat(match.group("ts"))
        except ValueError:
            continue
        rows.append((timestamp, match.group("text").strip()))
    return rows


def fmt_seconds(value):
    return "PENDIENTE DE PRUEBA LOCAL" if value is None else f"{value:.3f} s"


def main() -> int:
    parser = argparse.ArgumentParser(description="Sprint 1 automatic metrics.")
    parser.add_argument("session_dir", type=Path)
    args = parser.parse_args()

    session = args.session_dir
    transcript = session / "transcript_live.txt"
    if not transcript.is_file():
        raise SystemExit(f"No existe: {transcript}")

    rows = parse_transcript(transcript)
    intervals = [
        (rows[i][0] - rows[i - 1][0]).total_seconds()
        for i in range(1, len(rows))
    ]

    span = None
    if len(rows) >= 2:
        span = (rows[-1][0] - rows[0][0]).total_seconds()

    gracias = sum(
        1 for _, text in rows if re.search(r"\bgracias\b", text, re.IGNORECASE)
    )

    date_value = rows[0][0].date().isoformat() if rows else ""

    content = f"""# Sprint 1 — Métricas

## Sesión
- Fecha: {date_value}
- Duración: PENDIENTE DE PRUEBA LOCAL
- Fuente: CABLE Output #2
- Modelo: ggml-large-v3-turbo.bin
- Configuración: --step 1000 --length 8000 --keep 1000 -nf -c 2 -l es -t 4
- Backend: Vulkan

## Continuidad
- Crashes: PENDIENTE DE PRUEBA LOCAL
- Reinicios manuales: PENDIENTE DE PRUEBA LOCAL
- Número de bloques: {len(rows)}
- Intervalo medio: {fmt_seconds(mean(intervals) if intervals else None)}
- Intervalo máximo: {fmt_seconds(max(intervals) if intervals else None)}
- Span entre primer y último bloque: {fmt_seconds(span)}

## Latencia boca → log
- Método: 5 frases de referencia con tiempo conocido
- Referencias utilizadas: PENDIENTE DE PRUEBA LOCAL
- Mediana: PENDIENTE DE PRUEBA LOCAL
- Peor caso: PENDIENTE DE PRUEBA LOCAL

## Cascadas / repeticiones
- Sin filtro: PENDIENTE DE PRUEBA LOCAL
- Con filtro: {gracias} ocurrencias de "gracias" detectadas automáticamente
- Observaciones: PENDIENTE DE REVISIÓN MANUAL

## Recursos
- VRAM máxima: PENDIENTE DE PRUEBA LOCAL
- CPU máxima: PENDIENTE DE PRUEBA LOCAL

## Revisión manual
- Duración revisada: PENDIENTE DE PRUEBA LOCAL
- Preguntas detectadas correctamente: PENDIENTE DE PRUEBA LOCAL
- Preguntas problemáticas: PENDIENTE DE PRUEBA LOCAL
- Errores relevantes: PENDIENTE DE PRUEBA LOCAL

## Veredicto
- PENDIENTE DE VALIDACIÓN LOCAL

## Observaciones
- El timestamp del transcript representa llegada al pipeline/log, no momento de habla.
- El span calculado usa el primer y último bloque recibido; no sustituye la duración real de la sesión.
"""
    output = session / "s1_metricas.md"
    output.write_text(content, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
