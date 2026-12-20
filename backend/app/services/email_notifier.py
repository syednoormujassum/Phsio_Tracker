from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings


class EmailNotifier:
    def __init__(self, settings: Settings):
        self.settings = settings

    def send_report_ready(self, recipient: str, report_url: str) -> None:
        if not self.settings.smtp_host or not self.settings.smtp_from:
            raise RuntimeError("EMAIL_NOT_CONFIGURED")
        message = EmailMessage()
        message["From"] = self.settings.smtp_from
        message["To"] = recipient
        message["Subject"] = "Your weekly physiotherapy attendance report is ready"
        message.set_content(f"Sign in to review the weekly report: {report_url}")
        if self.settings.smtp_secure:
            client = smtplib.SMTP_SSL(self.settings.smtp_host, self.settings.smtp_port, timeout=15)
        else:
            client = smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=15)
        with client:
            if not self.settings.smtp_secure:
                client.starttls(context=ssl.create_default_context())
            if self.settings.smtp_user:
                client.login(self.settings.smtp_user, self.settings.smtp_password)
            client.send_message(message)
