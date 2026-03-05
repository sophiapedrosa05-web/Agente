from __future__ import annotations

import json
from typing import Any

from analyst.data.models import ReportData

# --- Tool definitions (JSON Schema for OpenAI function calling) ---

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_filler_ranking",
            "description": (
                "Obtiene el ranking de llenadoras ordenadas por porcentaje de "
                "perdida (de mayor a menor). Retorna nombre, planta, % de perdida, "
                "cajas esperadas/reales/perdidas, desempeno y horas de paro."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Cantidad de llenadoras a retornar (default: todas las disponibles)",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_filler_details",
            "description": (
                "Obtiene el detalle de una llenadora especifica: planta, % de perdida, "
                "cajas esperadas/reales/perdidas, desempeno, horas de paro, "
                "razones de paro rankeadas por frecuencia por hora de paro "
                "(con categoria de horimetro), y contexto historico mensual."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "filler_name": {
                        "type": "string",
                        "description": "Nombre exacto de la llenadora",
                    }
                },
                "required": ["filler_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_overall_summary",
            "description": (
                "Obtiene el resumen general: semana del reporte, "
                "total de llenadoras, % de perdida promedio general, "
                "cajas perdidas y esperadas totales, y resumen por planta."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_plant_ranking",
            "description": (
                "Obtiene el ranking de plantas ordenadas por % de perdida promedio. "
                "Incluye cantidad de llenadoras, cajas perdidas totales, "
                "horas de paro totales, y la peor llenadora de cada planta."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
]


class ToolContext:
    """Vincula los datos pre-procesados a las funciones del agente."""

    def __init__(self, report_data: ReportData) -> None:
        self._data = report_data
        self._fillers_by_name = {f.name: f for f in report_data.top_fillers}

    def dispatch(self, name: str, arguments: dict[str, Any]) -> str:
        """Ejecuta la tool y retorna el resultado como JSON string."""
        if name == "get_filler_ranking":
            return self._get_filler_ranking(arguments.get("limit"))
        elif name == "get_filler_details":
            return self._get_filler_details(arguments["filler_name"])
        elif name == "get_overall_summary":
            return self._get_overall_summary()
        elif name == "get_plant_ranking":
            return self._get_plant_ranking()
        else:
            return json.dumps({"error": f"Tool desconocida: {name}"})

    def _get_filler_ranking(self, limit: int | None = None) -> str:
        fillers = self._data.top_fillers
        if limit is not None:
            fillers = fillers[:limit]
        ranking = [
            {
                "posicion": i + 1,
                "llenadora": f.name,
                "planta": f.plant,
                "perdida_pct": f.loss_pct,
                "cajas_esperadas": f.expected_cases,
                "cajas_reales": f.actual_cases,
                "cajas_perdidas": f.lost_cases,
                "desempeno": f.performance,
                "horas_de_paro": f.total_downtime_hours,
            }
            for i, f in enumerate(fillers)
        ]
        return json.dumps(ranking, ensure_ascii=False)

    def _get_filler_details(self, filler_name: str) -> str:
        filler = self._fillers_by_name.get(filler_name)
        if filler is None:
            return json.dumps(
                {"error": f"Llenadora no encontrada: {filler_name}"},
                ensure_ascii=False,
            )
        detail: dict[str, Any] = {
            "llenadora": filler.name,
            "planta": filler.plant,
            "perdida_pct": filler.loss_pct,
            "cajas_esperadas": filler.expected_cases,
            "cajas_reales": filler.actual_cases,
            "cajas_perdidas": filler.lost_cases,
            "desempeno": filler.performance,
            "horas_de_paro": filler.total_downtime_hours,
            "razones_de_paro": [
                {
                    "razon": s.reason,
                    "categoria": s.category,
                    "horas_totales": s.total_hours,
                    "ocurrencias": s.occurrences,
                    "frecuencia_por_hora": s.frequency_per_hour,
                }
                for s in filler.top_stoppages
            ],
        }
        if filler.hist_avg_loss_hours is not None:
            detail["promedio_mensual_historico_horas_paro"] = filler.hist_avg_loss_hours
        return json.dumps(detail, ensure_ascii=False)

    def _get_overall_summary(self) -> str:
        d = self._data
        summary: dict[str, Any] = {
            "semana": d.period_week,
            "total_llenadoras": d.total_fillers,
            "perdida_pct_promedio_general": d.overall_avg_loss_pct,
            "cajas_perdidas_totales": d.overall_total_lost_cases,
            "cajas_esperadas_totales": d.overall_total_expected_cases,
            "plantas": [
                {
                    "planta": p.name,
                    "llenadoras": p.filler_count,
                    "perdida_pct_promedio": p.avg_loss_pct,
                    "cajas_perdidas": p.total_lost_cases,
                    "horas_de_paro": p.total_downtime_hours,
                }
                for p in d.plant_summaries
            ],
        }
        return json.dumps(summary, ensure_ascii=False)

    def _get_plant_ranking(self) -> str:
        ranking = [
            {
                "posicion": i + 1,
                "planta": p.name,
                "llenadoras": p.filler_count,
                "perdida_pct_promedio": p.avg_loss_pct,
                "cajas_perdidas_totales": p.total_lost_cases,
                "horas_de_paro_totales": p.total_downtime_hours,
                "peor_llenadora": p.worst_filler,
            }
            for i, p in enumerate(self._data.plant_summaries)
        ]
        return json.dumps(ranking, ensure_ascii=False)
