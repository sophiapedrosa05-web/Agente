from __future__ import annotations

import logging
import smtplib
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from analyst.config import Settings

logger = logging.getLogger(__name__)


def send_report(settings: Settings, html_body: str) -> None:
    """Envía el reporte HTML por correo a los destinatarios configurados."""
    today = date.today().strftime("%Y-%m-%d")
    subject = f"{settings.email_subject_prefix} - {today}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.email_from
    msg["To"] = ", ".join(settings.email_recipients)

    msg.attach(MIMEText(html_body, "html", "utf-8"))

    logger.info(
        "Enviando email a %d destinatarios via %s:%d",
        len(settings.email_recipients),
        settings.smtp_host,
        settings.smtp_port,
    )

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        if settings.smtp_use_tls:
            server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.sendmail(
            settings.email_from,
            settings.email_recipients,
            msg.as_string(),
        )

    logger.info("Email enviado exitosamente")
