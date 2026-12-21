"""Transactional e-mail after a purchase: signed download links for the book."""
from __future__ import annotations

import html
import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

from checkout.config import Settings

LOGGER = logging.getLogger("checkout.email")


def _plain_text(settings: Settings, downloads: list[dict[str, Any]]) -> str:
    lines = [
        "Danke für deinen Kauf.",
        "",
        "Dein Buch ist da. Hier sind deine Download-Links (Buch als PDF + EPUB, 15 Vorlagen zum Ausdrucken, Notfallkarte, 7-Tage-Start):",
    ]
    for item in downloads:
        lines.append(f"- {item['label']}: {item['url']}")
    lines += [
        "",
        f"Die Links sind {settings.download_token_days} Tage gültig.",
        f"Du hast {settings.guarantee_days} Tage Geld-zurück-Garantie.",
        "Fragen? Antworte einfach auf diese E-Mail.",
        "",
        "Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung.",
    ]
    return "\n".join(lines)


def _html_text(settings: Settings, downloads: list[dict[str, Any]]) -> str:
    buttons = []
    for item in downloads:
        label = html.escape(str(item["label"]))
        url = html.escape(str(item["url"]), quote=True)
        buttons.append(
            '<tr><td style="padding:5px 0;">'
            f'<a href="{url}" style="display:block;background:#241a2b;color:#FFFFFF;'
            "text-decoration:none;padding:12px 16px;border-radius:4px;font-weight:700;"
            f'font-size:15px;">{label} herunterladen</a></td></tr>'
        )
    support = html.escape(settings.support_email)
    guarantee = html.escape(str(settings.guarantee_days))
    token_days = html.escape(str(settings.download_token_days))
    button_html = "".join(buttons)
    return f"""<!doctype html>
<html lang="de">
<body style="margin:0;padding:0;background:#FBF6EE;color:#1C1C1A;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#FBF6EE;padding:28px 12px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#FFFFFF;border:1px solid #E2D5C2;border-radius:6px;overflow:hidden;">
        <tr><td style="background:#241a2b;padding:22px 26px;">
          <div style="color:#F0C48F;font-size:12px;letter-spacing:.16em;text-transform:uppercase;">Was du sagst, wenn dein Kind nicht mehr zur Schule geht</div>
          <div style="color:#FFFFFF;font-size:25px;line-height:1.2;margin-top:6px;font-family:Georgia,serif;">Dein Buch ist da.</div>
        </td></tr>
        <tr><td style="padding:26px;">
          <p style="margin:0 0 10px;font-size:16px;line-height:1.55;">Danke für deinen Kauf. Hier sind deine Download-Links: das Buch als PDF und EPUB, die 15 Vorlagen zum Ausdrucken, die Notfallkarte und der 7-Tage-Start.</p>
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{button_html}</table>
          <p style="margin:18px 0 0;font-size:14px;line-height:1.55;color:#5D5A52;">Die Links sind {token_days} Tage gültig. Du hast {guarantee} Tage Geld-zurück-Garantie. Fragen? Antworte einfach auf diese E-Mail oder schreib an <a href="mailto:{support}" style="color:#241a2b;">{support}</a>.</p>
          <p style="margin:18px 0 0;font-size:12px;line-height:1.5;color:#7A766C;">Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung.</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def send_book_email(
    settings: Settings,
    email: str,
    downloads: list[dict[str, Any]],
    reference: str = "",
) -> bool:
    """Send the purchased book as signed download links (no attachments).

    Returns True only when the SMTP server accepted the message. Missing SMTP
    configuration or a missing customer address is logged and treated as a
    no-op so a paid checkout never fails because of e-mail delivery.
    """
    if not settings.email_configured:
        LOGGER.warning("SMTP nicht konfiguriert; Buchmail für %s übersprungen.", reference or email)
        return False
    if not email:
        LOGGER.warning("Keine E-Mail-Adresse; Buchmail für %s übersprungen.", reference)
        return False
    if not downloads:
        LOGGER.warning("Keine Download-Links; Buchmail für %s übersprungen.", reference or email)
        return False

    message = EmailMessage()
    message["Subject"] = "Dein Buch ist da — Was du sagst, wenn dein Kind nicht mehr zur Schule geht"
    message["From"] = settings.smtp_from
    message["To"] = email
    if settings.support_email:
        message["Reply-To"] = settings.support_email
    if reference:
        message["X-Order-Reference"] = reference
    message.set_content(_plain_text(settings, downloads))
    message.add_alternative(_html_text(settings, downloads), subtype="html")

    try:
        context = ssl.create_default_context()
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=30,
                context=context,
            ) as server:
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(
                settings.smtp_host,
                settings.smtp_port,
                timeout=30,
            ) as server:
                server.starttls(context=context)
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(message)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning(
            "Buchmail an %s konnte nicht gesendet werden (%s): %s",
            email,
            reference or "-",
            exc,
        )
        return False

    LOGGER.info("Buchmail an %s gesendet (%s)", email, reference or "-")
    return True


def _widerruf_lines(*, name: str, email: str, order_id: str, note: str, reference: str, received_at: str, confirmation: bool) -> str:
    lines = [
        "Bestätigung deines Widerrufs" if confirmation else "Widerruf eingegangen",
        "",
        f"Name: {name}",
        f"E-Mail: {email}",
        f"Bestellnummer (falls angegeben): {order_id or '–'}",
        f"Nachricht: {note or '–'}",
        f"Eingang: {received_at}",
        f"Referenz: {reference}",
        "",
    ]
    if confirmation:
        lines += [
            "Hiermit bestätigen wir den Eingang deines Widerrufs (Inhalt, Datum und Uhrzeit).",
            "Der Widerruf betrifft den Vertrag über „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“.",
            "",
            "Fragen? Antworte einfach auf diese E-Mail.",
        ]
    else:
        lines += ["Bitte prüfe den Widerruf und erstatte den Kaufpreis, falls zutreffend."]
    lines += ["", "Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung."]
    return chr(10).join(lines)


def send_widerruf_email(
    settings: Settings,
    email: str,
    *,
    name: str,
    order_id: str = "",
    note: str = "",
    reference: str,
    received_at: str,
    confirmation: bool = True,
) -> bool:
    """Bestätigung des Widerrufs auf dauerhaftem Datenträger (E-Mail, § 356a BGB).

    Wird an den Verbraucher geschickt (Bestätigung mit Inhalt, Datum, Uhrzeit) und
    als Kopie an den Support. Gibt True zurück, wenn der SMTP-Server die Mail annahm.
    """
    if not settings.email_configured:
        LOGGER.warning("SMTP nicht konfiguriert; Widerrufsmail (%s) übersprungen.", reference)
        return False
    subject_prefix = "Bestätigung deines Widerrufs" if confirmation else "Widerruf eingegangen"
    body = _widerruf_lines(
        name=name,
        email=email,
        order_id=order_id,
        note=note,
        reference=reference,
        received_at=received_at,
        confirmation=confirmation,
    )
    msg = EmailMessage()
    msg["Subject"] = f"{subject_prefix} — {reference}"
    msg["From"] = settings.smtp_from
    msg["To"] = email
    if settings.support_email:
        msg["Reply-To"] = settings.support_email
    msg["X-Withdrawal-Reference"] = reference
    msg.set_content(body)
    try:
        context = ssl.create_default_context()
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=30, context=context) as server:
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
                server.starttls(context=context)
                if settings.smtp_user:
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("Widerrufsmail an %s konnte nicht gesendet werden (%s): %s", email, reference, exc)
        return False
    LOGGER.info("Widerrufsmail an %s gesendet (%s)", email, reference)
    return True
