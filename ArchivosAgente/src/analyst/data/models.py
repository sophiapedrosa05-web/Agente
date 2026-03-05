from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StoppageReason:
    reason: str
    category: str              # Horimetro (Desempeno, Equipo, Proceso, etc.)
    total_hours: float         # Horas totales de paro
    occurrences: int           # Numero de ocurrencias
    frequency_per_hour: float  # ocurrencias / total_hours


@dataclass(frozen=True)
class FillerStats:
    name: str
    plant: str
    loss_pct: float            # % de Perdida (ya como porcentaje, ej: 64.85)
    expected_cases: float      # Cajas Esperadas
    actual_cases: float        # Cajas Reales
    lost_cases: float          # Cajas Perdidas
    performance: float         # Desempeno (ratio)
    total_downtime_hours: float
    top_stoppages: list[StoppageReason] = field(default_factory=list)
    hist_avg_loss_hours: float | None = None  # Promedio mensual de horas de paro


@dataclass(frozen=True)
class PlantSummary:
    name: str
    filler_count: int
    avg_loss_pct: float
    total_lost_cases: float
    total_downtime_hours: float
    worst_filler: str          # Nombre de la peor llenadora


@dataclass(frozen=True)
class ReportData:
    period_week: str                    # "08 2026"
    total_fillers: int
    overall_avg_loss_pct: float
    overall_total_lost_cases: float
    overall_total_expected_cases: float
    top_fillers: list[FillerStats] = field(default_factory=list)
    plant_summaries: list[PlantSummary] = field(default_factory=list)
