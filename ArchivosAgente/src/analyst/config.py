from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _bool(val: str) -> bool:
    return val.strip().lower() in ("true", "1", "yes")


@dataclass(frozen=True)
class Settings:
    # LLM
    llm_base_url: str
    llm_api_key: str
    llm_model: str

    # Google Drive
    gdrive_key_path: Path
    gdrive_folder_id: str

    # Data
    data_dir: Path

    # SMTP
    smtp_host: str
    smtp_port: int
    smtp_use_tls: bool
    smtp_user: str
    smtp_password: str
    email_from: str
    email_recipients: list[str]
    email_subject_prefix: str

    # Agent
    agent_max_iterations: int
    agent_temperature: float
    top_fillers_count: int
    top_stoppages_count: int

    # Logs
    log_level: str
    log_file: Path


def load_settings(env_path: str | Path | None = None) -> Settings:
    load_dotenv(env_path or ".env")

    def env(key: str, default: str | None = None) -> str:
        val = os.getenv(key, default)
        if val is None:
            raise ValueError(f"Variable de entorno requerida: {key}")
        return val

    recipients_raw = env("EMAIL_RECIPIENTS", "joseyague@tec.mx")
    recipients = [r.strip() for r in recipients_raw.split(",") if r.strip()]

    return Settings(
        llm_base_url=env("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"),
        llm_api_key=env("LLM_API_KEY"),
        llm_model=env("LLM_MODEL", "gemini-1.5-flash"),
        gdrive_key_path=Path(env("GDRIVE_SERVICE_ACCOUNT_KEY", "credentials/service_account.json")),
        gdrive_folder_id=env("GDRIVE_FOLDER_ID", ""),
        data_dir=Path(env("DATA_DIR", "data/current")),
        smtp_host=env("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(env("SMTP_PORT", "587")),
        smtp_use_tls=_bool(env("SMTP_USE_TLS", "true")),
        smtp_user=env("SMTP_USER"),
        smtp_password=env("SMTP_PASSWORD"),
        email_from=env("EMAIL_FROM"),
        email_recipients=recipients,
        email_subject_prefix=env(
            "EMAIL_SUBJECT_PREFIX", "[Analyst] Reporte Semanal de Llenadoras"
        ),
        agent_max_iterations=int(env("AGENT_MAX_ITERATIONS", "10")),
        agent_temperature=float(env("AGENT_TEMPERATURE", "0.3")),
        top_fillers_count=int(env("TOP_FILLERS_COUNT", "10")),
        top_stoppages_count=int(env("TOP_STOPPAGES_COUNT", "3")),
        log_level=env("LOG_LEVEL", "INFO"),
        log_file=Path(env("LOG_FILE", "logs/analyst.log")),
    )
