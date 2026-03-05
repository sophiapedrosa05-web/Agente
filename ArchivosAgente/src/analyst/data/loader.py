from __future__ import annotations

import logging

import duckdb

from analyst.config import Settings

logger = logging.getLogger(__name__)

CSV_ANNUAL = "TABLADEVINCULACIONANUAL.csv"
CSV_WEEKLY = "TABLADEVINCULACIONCONAGENTE.csv"
CSV_CAJAS = "TABLADEVINCULACIONCONAGENTECAJAS.csv"


def _escaped_path(path: str) -> str:
    """Escapa comillas simples en un path para usar en SQL."""
    return path.replace("'", "''")


def create_connection(settings: Settings) -> duckdb.DuckDBPyConnection:
    """Crea conexion DuckDB en memoria y registra los 3 CSVs como views."""
    con = duckdb.connect(":memory:")

    annual_path = _escaped_path(str(settings.data_dir / CSV_ANNUAL))
    weekly_path = _escaped_path(str(settings.data_dir / CSV_WEEKLY))
    cajas_path = _escaped_path(str(settings.data_dir / CSV_CAJAS))

    logger.info("Cargando CSVs desde %s", settings.data_dir)

    con.execute(f"CREATE VIEW annual AS SELECT * FROM read_csv_auto('{annual_path}')")
    con.execute(f"CREATE VIEW weekly_downtime AS SELECT * FROM read_csv_auto('{weekly_path}')")
    con.execute(f"CREATE VIEW weekly_cajas AS SELECT * FROM read_csv_auto('{cajas_path}')")

    # Log row counts
    for view in ("annual", "weekly_downtime", "weekly_cajas"):
        count = con.execute(f"SELECT COUNT(*) FROM {view}").fetchone()[0]
        logger.info("  %s: %d filas", view, count)

    return con
