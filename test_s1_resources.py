from pathlib import Path

from metricas_s1 import resource_metrics


def test_resource_metrics_reads_maxima(tmp_path: Path):
    session = tmp_path
    (session / "resource_usage.csv").write_text(
        "timestamp,pid,cpu_percent_process_tree,rss_mb_process_tree,gpu_dedicated_total_mb\n"
        "t1,1,12.5,100,512\n"
        "t2,1,48.0,110,768\n"
        "t3,1,32.0,105,640\n",
        encoding="utf-8",
    )

    cpu, gpu, rows = resource_metrics(session)

    assert cpu == 48.0
    assert gpu == 768.0
    assert rows == 3
