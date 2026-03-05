from __future__ import annotations

import logging
import sys
from pathlib import Path

from analyst.config import load_settings
from analyst.data.loader import CSV_ANNUAL, CSV_CAJAS, CSV_WEEKLY

CSV_FILENAMES = [CSV_ANNUAL, CSV_WEEKLY, CSV_CAJAS]


def _setup_logging(level: str, log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> None:
    settings = load_settings()
    _setup_logging(settings.log_level, settings.log_file)
    logger = logging.getLogger(__name__)

    logger.info("=== Analyst Agent iniciando ===")

    # --- Paso 0: Descargar CSVs de Google Drive (si esta configurado) ---
    csvs_exist = all((settings.data_dir / f).exists() for f in CSV_FILENAMES)

    if settings.gdrive_folder_id and not csvs_exist:
        logger.info("Descargando CSVs desde Google Drive...")
        try:
            from analyst.gdrive.downloader import download_latest_csvs

            download_latest_csvs(
                key_path=settings.gdrive_key_path,
                folder_id=settings.gdrive_folder_id,
                csv_filenames=CSV_FILENAMES,
                dest_dir=settings.data_dir,
            )
        except Exception:
            logger.exception("Error al descargar CSVs de Google Drive")
            raise
    elif csvs_exist:
        logger.info("CSVs locales encontrados en %s, saltando descarga", settings.data_dir)
    else:
        logger.error(
            "No hay CSVs en %s y GDRIVE_FOLDER_ID no esta configurado", settings.data_dir
        )
        raise FileNotFoundError(
            f"No se encontraron CSVs en {settings.data_dir}. "
            "Configura GDRIVE_FOLDER_ID o coloca los CSVs manualmente."
        )

    # --- Paso 1: Cargar y preprocesar con DuckDB ---
    from analyst.data.loader import create_connection
    from analyst.data.preprocessor import build_report_data

    try:
        con = create_connection(settings)
        report_data = build_report_data(con, settings)
        con.close()
    except Exception:
        logger.exception("Error al procesar datos con DuckDB")
        raise

    if report_data.total_fillers == 0:
        logger.warning("No hay datos de llenadoras. Abortando.")
        return

    # --- Paso 2: Ejecutar agente ---
    from analyst.agent.client import create_client
    from analyst.agent.loop import run_analysis, run_html_generation
    from analyst.agent.tools import ToolContext

    client = create_client(settings)
    tool_ctx = ToolContext(report_data)

    html_body: str | None = None
    try:
        analysis = run_analysis(client, settings, tool_ctx)
        logger.info("Analisis completado (%d caracteres)", len(analysis))

        html_body = run_html_generation(client, settings, analysis)
        logger.info("HTML generado (%d caracteres)", len(html_body))
    except Exception:
        logger.exception("Error en el agente, usando template de respaldo")

    # Fallback si el agente fallo
    if not html_body or not html_body.strip():
        logger.warning("Usando template HTML de respaldo")
        from analyst.email.templates import build_fallback_html

        html_body = build_fallback_html(report_data)

    # --- Paso 3: Enviar email ---
    from analyst.email.sender import send_report

    try:
        send_report(settings, html_body)
    except Exception:
        logger.exception("Error al enviar email")
        raise

    logger.info("=== Analyst Agent finalizado exitosamente ===")


if __name__ == "__main__":
    main()
