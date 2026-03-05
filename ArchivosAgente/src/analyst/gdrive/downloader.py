from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from pathlib import Path

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
_DATE_RE = re.compile(r"^(\d{2})-(\d{2})-(\d{4})$")


def _build_service(key_path: Path):
    """Crea servicio Drive v3 autenticado con Service Account."""
    creds = Credentials.from_service_account_file(str(key_path), scopes=SCOPES)
    return build("drive", "v3", credentials=creds)


def _list_date_subfolders(service, folder_id: str) -> list[tuple[datetime, str, str]]:
    """Lista subcarpetas con patron DD-MM-YYYY, retorna (fecha, nombre, id) ordenadas desc."""
    query = (
        f"'{folder_id}' in parents "
        "and mimeType = 'application/vnd.google-apps.folder' "
        "and trashed = false"
    )
    results = (
        service.files()
        .list(q=query, fields="files(id, name)", pageSize=100)
        .execute()
    )

    folders: list[tuple[datetime, str, str]] = []
    for f in results.get("files", []):
        m = _DATE_RE.match(f["name"])
        if m:
            day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            try:
                dt = datetime(year, month, day)
                folders.append((dt, f["name"], f["id"]))
            except ValueError:
                logger.warning("Fecha invalida en nombre de carpeta: %s", f["name"])

    folders.sort(key=lambda x: x[0], reverse=True)
    return folders


def _find_most_recent_folder(service, folder_id: str) -> tuple[str, str]:
    """Retorna (nombre, id) de la carpeta mas reciente."""
    folders = _list_date_subfolders(service, folder_id)
    if not folders:
        raise FileNotFoundError(
            f"No se encontraron carpetas con patron DD-MM-YYYY en folder {folder_id}"
        )
    _, name, fid = folders[0]
    logger.info("Carpeta mas reciente: %s (id=%s)", name, fid)
    return name, fid


def _download_file(service, file_id: str, dest_path: Path) -> None:
    """Descarga un archivo de Drive a disco."""
    request = service.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request)

    done = False
    while not done:
        _, done = downloader.next_chunk()

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(buf.getvalue())
    logger.info("Descargado: %s (%d bytes)", dest_path.name, dest_path.stat().st_size)


def download_latest_csvs(
    key_path: Path,
    folder_id: str,
    csv_filenames: list[str],
    dest_dir: Path,
) -> list[Path]:
    """Entry point: descarga los CSVs de la carpeta mas reciente a dest_dir.

    Args:
        key_path: Ruta al JSON de la Service Account.
        folder_id: ID del folder raiz (AgenteGEPP) en Google Drive.
        csv_filenames: Lista de nombres de archivos CSV esperados.
        dest_dir: Directorio local donde guardar los CSVs.

    Returns:
        Lista de Paths de los archivos descargados.
    """
    service = _build_service(key_path)
    folder_name, recent_id = _find_most_recent_folder(service, folder_id)

    # Listar archivos en la carpeta mas reciente
    query = f"'{recent_id}' in parents and trashed = false"
    results = (
        service.files()
        .list(q=query, fields="files(id, name)", pageSize=100)
        .execute()
    )
    files_by_name = {f["name"]: f["id"] for f in results.get("files", [])}

    # Validar que los CSVs esperados existen
    missing = [n for n in csv_filenames if n not in files_by_name]
    if missing:
        raise FileNotFoundError(
            f"CSVs faltantes en carpeta '{folder_name}': {missing}. "
            f"Archivos disponibles: {list(files_by_name.keys())}"
        )

    # Descargar
    dest_dir.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []
    for name in csv_filenames:
        dest = dest_dir / name
        _download_file(service, files_by_name[name], dest)
        downloaded.append(dest)

    logger.info(
        "Descargados %d CSVs de carpeta '%s' a %s",
        len(downloaded),
        folder_name,
        dest_dir,
    )
    return downloaded
