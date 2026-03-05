from __future__ import annotations

import logging

import duckdb

from analyst.config import Settings
from analyst.data.models import FillerStats, PlantSummary, ReportData, StoppageReason

logger = logging.getLogger(__name__)


def _detect_loss_pct_scale(con: duckdb.DuckDBPyConnection) -> float:
    """Detecta si % de Perdida viene como decimal (0.65) o porcentaje (65.0)."""
    row = con.execute(
        'SELECT MAX(ABS("% de Perdida")) FROM weekly_cajas'
    ).fetchone()
    max_val = row[0] if row else 0
    # Si el valor maximo absoluto es < 1.0, esta en formato decimal
    return 100.0 if max_val < 1.0 else 1.0


def _get_period_week(con: duckdb.DuckDBPyConnection) -> str:
    """Obtiene el periodo (semana) del reporte."""
    row = con.execute(
        'SELECT "Weeks in Calendar DateTime" FROM weekly_cajas LIMIT 1'
    ).fetchone()
    return row[0] if row else "desconocido"


def _get_top_fillers(
    con: duckdb.DuckDBPyConnection, scale: float, limit: int
) -> list[dict]:
    """Top N fillers por % de perdida (descendente, solo positivos)."""
    rows = con.execute(
        """
        SELECT
            c."Machine Name",
            c."Plant",
            c."% de Perdida" * ? AS loss_pct,
            c."Cajas Esperadas",
            c."Cajas Reales",
            c."Cajas Perdidas contra esperadas",
            c."Desempeno",
            COALESCE(d.total_hours, 0) AS total_downtime_hours
        FROM weekly_cajas c
        LEFT JOIN (
            SELECT "Llenadora", SUM("Total de Horas de Paro") AS total_hours
            FROM weekly_downtime
            GROUP BY "Llenadora"
        ) d ON c."Machine Name" = d."Llenadora"
        WHERE c."% de Perdida" > 0
        ORDER BY c."% de Perdida" DESC
        LIMIT ?
        """,
        [scale, limit],
    ).fetchall()

    return [
        {
            "name": r[0],
            "plant": r[1],
            "loss_pct": round(r[2], 2),
            "expected_cases": round(r[3], 2),
            "actual_cases": round(r[4], 2),
            "lost_cases": round(r[5], 2),
            "performance": round(r[6], 4),
            "total_downtime_hours": round(r[7], 2),
        }
        for r in rows
    ]


def _get_top_stoppages(
    con: duckdb.DuckDBPyConnection, filler_name: str, limit: int
) -> list[StoppageReason]:
    """Top N razones de paro por frecuencia/hora para una llenadora."""
    rows = con.execute(
        """
        SELECT
            "Razon",
            "Horimetro",
            SUM("Total de Horas de Paro") AS total_hours,
            COUNT(*) AS occurrences,
            COUNT(*) / NULLIF(SUM("Total de Horas de Paro"), 0) AS freq_per_hour
        FROM weekly_downtime
        WHERE "Llenadora" = ?
        GROUP BY "Razon", "Horimetro"
        HAVING SUM("Total de Horas de Paro") > 0
        ORDER BY freq_per_hour DESC
        LIMIT ?
        """,
        [filler_name, limit],
    ).fetchall()

    return [
        StoppageReason(
            reason=r[0] or "Sin especificar",
            category=r[1] or "Sin categoria",
            total_hours=round(r[2], 4),
            occurrences=int(r[3]),
            frequency_per_hour=round(r[4], 2) if r[4] is not None else 0.0,
        )
        for r in rows
    ]


def _get_hist_avg_hours(
    con: duckdb.DuckDBPyConnection, filler_name: str
) -> float | None:
    """Promedio mensual historico de horas de paro (tabla anual)."""
    row = con.execute(
        """
        SELECT AVG(monthly_total) AS avg_monthly_hours
        FROM (
            SELECT "Months in Calendar DateTime",
                   SUM("Total de Horas de Paro") AS monthly_total
            FROM annual
            WHERE "Llenadora" = ?
            GROUP BY "Months in Calendar DateTime"
        )
        """,
        [filler_name],
    ).fetchone()
    if row and row[0] is not None:
        return round(row[0], 2)
    return None


def _get_plant_summaries(
    con: duckdb.DuckDBPyConnection, scale: float
) -> list[PlantSummary]:
    """Resumen por planta."""
    rows = con.execute(
        """
        SELECT
            c."Plant",
            COUNT(DISTINCT c."Machine Name") AS filler_count,
            AVG(c."% de Perdida") * ? AS avg_loss_pct,
            SUM(c."Cajas Perdidas contra esperadas") AS total_lost_cases,
            COALESCE(d.total_hours, 0) AS total_downtime_hours
        FROM weekly_cajas c
        LEFT JOIN (
            SELECT "Planta", SUM("Total de Horas de Paro") AS total_hours
            FROM weekly_downtime
            GROUP BY "Planta"
        ) d ON c."Plant" = d."Planta"
        GROUP BY c."Plant", d.total_hours
        ORDER BY avg_loss_pct DESC
        """,
        [scale],
    ).fetchall()

    # Get worst filler per plant
    worst_fillers = {}
    worst_rows = con.execute(
        """
        SELECT "Plant", "Machine Name", "% de Perdida"
        FROM weekly_cajas
        WHERE ("Plant", "% de Perdida") IN (
            SELECT "Plant", MAX("% de Perdida")
            FROM weekly_cajas
            GROUP BY "Plant"
        )
        """
    ).fetchall()
    for wr in worst_rows:
        worst_fillers[wr[0]] = wr[1]

    return [
        PlantSummary(
            name=r[0],
            filler_count=int(r[1]),
            avg_loss_pct=round(r[2], 2),
            total_lost_cases=round(r[3], 2),
            total_downtime_hours=round(r[4], 2),
            worst_filler=worst_fillers.get(r[0], "N/A"),
        )
        for r in rows
    ]


def build_report_data(
    con: duckdb.DuckDBPyConnection, settings: Settings
) -> ReportData:
    """Construye ReportData completo a partir de queries DuckDB."""
    scale = _detect_loss_pct_scale(con)
    logger.info("Escala de %% de Perdida: x%.0f", scale)

    period_week = _get_period_week(con)
    logger.info("Periodo: semana %s", period_week)

    # Overall stats
    overall = con.execute(
        """
        SELECT
            COUNT(DISTINCT "Machine Name") AS total_fillers,
            AVG("% de Perdida") * ? AS avg_loss_pct,
            SUM("Cajas Perdidas contra esperadas") AS total_lost_cases,
            SUM("Cajas Esperadas") AS total_expected_cases
        FROM weekly_cajas
        """,
        [scale],
    ).fetchone()

    total_fillers = int(overall[0])
    overall_avg_loss_pct = round(overall[1], 2)
    overall_total_lost_cases = round(overall[2], 2)
    overall_total_expected_cases = round(overall[3], 2)

    # Top fillers
    filler_dicts = _get_top_fillers(con, scale, settings.top_fillers_count)

    top_fillers: list[FillerStats] = []
    for fd in filler_dicts:
        stoppages = _get_top_stoppages(con, fd["name"], settings.top_stoppages_count)
        hist_avg = _get_hist_avg_hours(con, fd["name"])
        top_fillers.append(
            FillerStats(
                name=fd["name"],
                plant=fd["plant"],
                loss_pct=fd["loss_pct"],
                expected_cases=fd["expected_cases"],
                actual_cases=fd["actual_cases"],
                lost_cases=fd["lost_cases"],
                performance=fd["performance"],
                total_downtime_hours=fd["total_downtime_hours"],
                top_stoppages=stoppages,
                hist_avg_loss_hours=hist_avg,
            )
        )

    # Plant summaries
    plant_summaries = _get_plant_summaries(con, scale)

    report = ReportData(
        period_week=period_week,
        total_fillers=total_fillers,
        overall_avg_loss_pct=overall_avg_loss_pct,
        overall_total_lost_cases=overall_total_lost_cases,
        overall_total_expected_cases=overall_total_expected_cases,
        top_fillers=top_fillers,
        plant_summaries=plant_summaries,
    )

    logger.info(
        "ReportData: %d llenadoras en top, %d plantas, semana %s",
        len(top_fillers),
        len(plant_summaries),
        period_week,
    )
    return report
