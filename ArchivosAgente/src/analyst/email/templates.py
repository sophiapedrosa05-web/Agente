from __future__ import annotations

from datetime import date

from analyst.data.models import ReportData


def _severity_style(pct: float) -> str:
    """Retorna estilos inline CSS segun severidad del porcentaje de perdida."""
    if pct > 40:
        return "background-color:#fed7d7;color:#c53030;font-weight:bold;"
    elif pct >= 20:
        return "background-color:#fefcbf;color:#975a16;font-weight:bold;"
    else:
        return "background-color:#c6f6d5;color:#276749;font-weight:bold;"


def build_fallback_html(report: ReportData) -> str:
    """HTML fallback si el agente falla. Genera un reporte basico."""
    today = date.today().strftime("%d/%m/%Y")

    # Build filler rows
    filler_rows = ""
    for i, f in enumerate(report.top_fillers):
        bg = "#f7fafc" if i % 2 == 0 else "#ffffff"
        sev = _severity_style(f.loss_pct)

        stoppage_rows = ""
        for s in f.top_stoppages:
            stoppage_rows += (
                f'<tr style="font-size:12px;">'
                f'<td style="padding:4px 8px;border:1px solid #e2e8f0;">{s.reason}</td>'
                f'<td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:center;">{s.category}</td>'
                f'<td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">{s.total_hours:.2f} h</td>'
                f'<td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:center;">{s.occurrences}</td>'
                f'<td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">{s.frequency_per_hour:.2f}</td>'
                f"</tr>"
            )

        stoppage_table = ""
        if stoppage_rows:
            stoppage_table = (
                f'<table style="border-collapse:collapse;width:100%;margin-top:4px;">'
                f'<tr style="background-color:#edf2f7;font-size:11px;">'
                f'<th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:left;">Razon de Paro</th>'
                f'<th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:center;">Categoria</th>'
                f'<th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">Horas</th>'
                f'<th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:center;">Ocurrencias</th>'
                f'<th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">Freq/Hora</th>'
                f"</tr>{stoppage_rows}</table>"
            )

        hist_note = ""
        if f.hist_avg_loss_hours is not None:
            hist_note = (
                f'<div style="font-size:11px;color:#718096;margin-top:4px;">'
                f"Promedio mensual historico: {f.hist_avg_loss_hours:.2f} h/mes"
                f"</div>"
            )

        filler_rows += (
            f'<tr style="background-color:{bg};">'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;">{i + 1}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;">{f.name}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;">{f.plant}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;{sev}">{f.loss_pct:.2f}%</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">{f.expected_cases:,.0f}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">{f.actual_cases:,.0f}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">{f.lost_cases:,.0f}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;">{f.performance:.2f}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">{f.total_downtime_hours:.1f} h</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;">{stoppage_table}{hist_note}</td>'
            f"</tr>"
        )

    # Build plant summary rows
    plant_rows = ""
    for i, p in enumerate(report.plant_summaries):
        bg = "#f7fafc" if i % 2 == 0 else "#ffffff"
        sev = _severity_style(p.avg_loss_pct)
        plant_rows += (
            f'<tr style="background-color:{bg};">'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;">{p.name}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;">{p.filler_count}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;{sev}">{p.avg_loss_pct:.2f}%</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">{p.total_lost_cases:,.0f}</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">{p.total_downtime_hours:.1f} h</td>'
            f'<td style="padding:8px 12px;border:1px solid #e2e8f0;">{p.worst_filler}</td>'
            f"</tr>"
        )

    return f"""\
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;font-family:Arial,sans-serif;font-size:14px;color:#2d3748;">
  <div style="background-color:#1a365d;color:#ffffff;padding:20px;text-align:center;">
    <h1 style="margin:0;font-size:22px;">Reporte Semanal de Llenadoras</h1>
    <p style="margin:5px 0 0;font-size:14px;">Semana: {report.period_week}</p>
  </div>

  <div style="padding:20px;">
    <h2 style="color:#1a365d;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">Resumen General</h2>
    <table style="border-collapse:collapse;margin-bottom:20px;">
      <tr>
        <td style="padding:4px 12px;font-weight:bold;">Total llenadoras:</td>
        <td style="padding:4px 12px;">{report.total_fillers}</td>
      </tr>
      <tr>
        <td style="padding:4px 12px;font-weight:bold;">Perdida promedio general:</td>
        <td style="padding:4px 12px;{_severity_style(report.overall_avg_loss_pct)}">{report.overall_avg_loss_pct:.2f}%</td>
      </tr>
      <tr>
        <td style="padding:4px 12px;font-weight:bold;">Cajas esperadas totales:</td>
        <td style="padding:4px 12px;">{report.overall_total_expected_cases:,.0f}</td>
      </tr>
      <tr>
        <td style="padding:4px 12px;font-weight:bold;">Cajas perdidas totales:</td>
        <td style="padding:4px 12px;">{report.overall_total_lost_cases:,.0f}</td>
      </tr>
    </table>

    <h2 style="color:#1a365d;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">Top Llenadoras por Perdida</h2>
    <table style="border-collapse:collapse;width:100%;">
      <thead>
        <tr style="background-color:#1a365d;color:#ffffff;">
          <th style="padding:8px 12px;border:1px solid #e2e8f0;">#</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:left;">Llenadora</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:left;">Planta</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;">% Perdida</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">Cajas Esperadas</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">Cajas Reales</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">Cajas Perdidas</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;">Desempeno</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">Horas Paro</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:left;">Razones de Paro</th>
        </tr>
      </thead>
      <tbody>
        {filler_rows}
      </tbody>
    </table>

    <h2 style="color:#1a365d;border-bottom:2px solid #e2e8f0;padding-bottom:8px;margin-top:30px;">Resumen por Planta</h2>
    <table style="border-collapse:collapse;width:100%;">
      <thead>
        <tr style="background-color:#1a365d;color:#ffffff;">
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:left;">Planta</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;">Llenadoras</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;">% Perdida Prom.</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">Cajas Perdidas</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">Horas Paro</th>
          <th style="padding:8px 12px;border:1px solid #e2e8f0;text-align:left;">Peor Llenadora</th>
        </tr>
      </thead>
      <tbody>
        {plant_rows}
      </tbody>
    </table>
  </div>

  <div style="background-color:#f7fafc;padding:15px 20px;text-align:center;color:#718096;font-size:12px;">
    <p style="margin:0;">Reporte generado automaticamente por Analyst Agent &mdash; {today}</p>
    <p style="margin:4px 0 0;font-style:italic;">
      Nota: Este reporte fue generado con la plantilla de respaldo.
    </p>
  </div>
</body>
</html>"""
