"""
SendGrid integration — FR-NT-01 (Email Notifications).

PRD §10.4 specifies SendGrid as the transactional email provider (not AWS SES).

This module provides a single `send_email()` helper and pre-built templates
for each notification type defined in FR-NT-01:
  - Compliance / license expiry alerts (30-day, 7-day, expired)
  - Maintenance schedule reminders
  - Fuel entry approval / rejection
  - Disposal request state changes

Design principles:
  - All sends are best-effort: failures are logged but never raise to the caller
    (a failed email must not roll back a database transaction).
  - If SENDGRID_API_KEY is empty (development), the email is logged to stdout
    so developers can see the rendered content without needing a real account.
  - HTML templates are inline strings here; move to Jinja2 files in Phase 2
    if the template count grows significantly.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Core send helper
# ---------------------------------------------------------------------------

@dataclass
class EmailMessage:
    to_email: str
    to_name: str
    subject: str
    html_content: str
    plain_text: Optional[str] = None


def send_email(msg: EmailMessage) -> bool:
    """
    Send a transactional email via SendGrid.

    If SENDGRID_API_KEY is empty (dev mode), logs the email to stdout and
    returns True so callers behave identically in development.

    Returns:
        True on success (or dev mode), False on error.
    """
    if not settings.sendgrid_api_key:
        # Dev mode: print instead of send
        logger.info(
            "[SendGrid DEV MODE] Would send email:\n"
            "  To: %s <%s>\n  Subject: %s\n---\n%s\n---",
            msg.to_name, msg.to_email, msg.subject,
            msg.plain_text or "(HTML only)"
        )
        return True

    try:
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail, Email, To, Content

        mail = Mail()
        mail.from_email = Email(settings.sendgrid_from_email, settings.sendgrid_from_name)
        mail.to = [To(msg.to_email, msg.to_name)]
        mail.subject = msg.subject
        mail.content = [Content("text/html", msg.html_content)]
        if msg.plain_text:
            mail.content.append(Content("text/plain", msg.plain_text))

        sg = SendGridAPIClient(settings.sendgrid_api_key)
        response = sg.send(mail)
        if response.status_code >= 400:
            logger.error("SendGrid error %s: %s", response.status_code, response.body)
            return False
        logger.info("Email sent to %s (status %s)", msg.to_email, response.status_code)
        return True

    except Exception as exc:
        logger.error("SendGrid exception: %s", exc, exc_info=True)
        return False


# ---------------------------------------------------------------------------
# Notification templates — FR-NT-01
# ---------------------------------------------------------------------------

def _base_html(title: str, body: str) -> str:
    """Minimal HTML email wrapper — consistent branding."""
    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><title>{title}</title></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
             background:#f8fafc; margin:0; padding:24px;">
  <div style="max-width:600px; margin:0 auto; background:#fff; border-radius:12px;
              border:1px solid #e2e8f0; overflow:hidden;">
    <div style="background:#0f172a; padding:20px 24px;">
      <span style="color:#fff; font-size:20px; font-weight:700;">⚡ FleetMX</span>
    </div>
    <div style="padding:24px;">
      <h2 style="color:#0f172a; margin-top:0;">{title}</h2>
      {body}
    </div>
    <div style="padding:12px 24px; background:#f8fafc; border-top:1px solid #e2e8f0;
                font-size:12px; color:#94a3b8;">
      This is an automated notification from FleetMX Fleet Management.
      Do not reply to this email.
    </div>
  </div>
</body>
</html>"""


def send_compliance_alert(
    to_email: str,
    to_name: str,
    entity_label: str,   # e.g. "Vehicle MH-12-AB-1234" or "Driver Ravi Kumar"
    compliance_item: str,  # e.g. "Insurance" or "Driver License"
    expiry_date: str,
    days_remaining: int,
) -> bool:
    """FR-NT-01: Send a compliance expiry alert email."""
    if days_remaining < 0:
        urgency = "🚨 EXPIRED"
        color = "#dc2626"
        message = f"The <strong>{compliance_item}</strong> for <strong>{entity_label}</strong> expired on <strong>{expiry_date}</strong>. Immediate action required."
    elif days_remaining <= 7:
        urgency = "⚠️ Expiring Very Soon"
        color = "#dc2626"
        message = f"The <strong>{compliance_item}</strong> for <strong>{entity_label}</strong> expires on <strong>{expiry_date}</strong> — only <strong>{days_remaining} days remaining</strong>."
    else:
        urgency = "📅 Expiring Soon"
        color = "#d97706"
        message = f"The <strong>{compliance_item}</strong> for <strong>{entity_label}</strong> expires on <strong>{expiry_date}</strong> — <strong>{days_remaining} days remaining</strong>."

    body = f"""
    <p style="color:#334155;">{message}</p>
    <div style="background:#fef2f2; border-left:4px solid {color}; padding:12px 16px;
                border-radius:4px; margin:16px 0;">
      <strong style="color:{color};">{urgency}</strong>
    </div>
    <p style="color:#64748b; font-size:14px;">
      Please log in to the FleetMX dashboard to renew this item and upload the
      updated documents before the expiry date.
    </p>"""

    return send_email(EmailMessage(
        to_email=to_email,
        to_name=to_name,
        subject=f"[FleetMX] {compliance_item} expiry alert — {entity_label}",
        html_content=_base_html(f"{compliance_item} Expiry Alert", body),
        plain_text=(
            f"FleetMX Compliance Alert\n\n"
            f"{message.replace('<strong>', '').replace('</strong>', '')}\n\n"
            f"Please log in to the FleetMX dashboard to take action."
        ),
    ))


def send_maintenance_reminder(
    to_email: str,
    to_name: str,
    vehicle_label: str,
    maintenance_type: str,
    scheduled_date: str,
    days_until: int,
) -> bool:
    """FR-NT-01: Send a maintenance schedule reminder."""
    body = f"""
    <p style="color:#334155;">
      A <strong>{maintenance_type}</strong> is scheduled for <strong>{vehicle_label}</strong>
      on <strong>{scheduled_date}</strong>
      ({days_until} day{"s" if days_until != 1 else ""} from now).
    </p>
    <p style="color:#64748b; font-size:14px;">
      Log in to FleetMX to view details, assign a service provider, or reschedule.
    </p>"""

    return send_email(EmailMessage(
        to_email=to_email,
        to_name=to_name,
        subject=f"[FleetMX] Maintenance reminder — {vehicle_label}",
        html_content=_base_html("Maintenance Reminder", body),
        plain_text=(
            f"FleetMX Maintenance Reminder\n\n"
            f"{maintenance_type} scheduled for {vehicle_label} on {scheduled_date} "
            f"({days_until} days from now)."
        ),
    ))


def send_fuel_approval_notification(
    to_email: str,
    to_name: str,
    vehicle_label: str,
    total_cost: float,
    date: str,
    approved: bool,
    rejection_reason: Optional[str] = None,
) -> bool:
    """FR-NT-01: Notify driver when their fuel entry is approved or rejected."""
    if approved:
        status_html = '<span style="color:#16a34a; font-weight:700;">✅ APPROVED</span>'
        detail = "<p style='color:#334155;'>Your fuel entry has been approved by Accounts. No further action needed.</p>"
    else:
        status_html = '<span style="color:#dc2626; font-weight:700;">❌ REJECTED</span>'
        reason_text = rejection_reason or "No reason provided."
        detail = f"""
        <p style="color:#334155;">Your fuel entry has been rejected by Accounts.</p>
        <div style="background:#fef2f2; border-left:4px solid #dc2626; padding:12px 16px; border-radius:4px;">
          <strong>Reason:</strong> {reason_text}
        </div>
        <p style="color:#64748b; font-size:14px; margin-top:12px;">
          Please correct the entry and resubmit, or contact your manager if you believe this is an error.
        </p>"""

    body = f"""
    <p>Your fuel entry for <strong>{vehicle_label}</strong> on <strong>{date}</strong>
       (₹{total_cost:,.2f}) has been reviewed:</p>
    <p style="font-size:20px;">{status_html}</p>
    {detail}"""

    subject_status = "Approved" if approved else "Rejected"
    return send_email(EmailMessage(
        to_email=to_email,
        to_name=to_name,
        subject=f"[FleetMX] Fuel entry {subject_status} — {vehicle_label}",
        html_content=_base_html(f"Fuel Entry {subject_status}", body),
        plain_text=(
            f"FleetMX Fuel Entry {subject_status}\n\n"
            f"Your fuel entry for {vehicle_label} on {date} (₹{total_cost:,.2f}) "
            f"has been {'approved' if approved else 'rejected'}."
            + (f"\nReason: {rejection_reason}" if rejection_reason else "")
        ),
    ))


def send_disposal_status_notification(
    to_email: str,
    to_name: str,
    vehicle_label: str,
    new_status: str,
    notes: Optional[str] = None,
) -> bool:
    """FR-NT-01: Notify Admin/Driver about a disposal request status change."""
    status_map = {
        "APPROVED": ("✅ Approved", "#16a34a"),
        "REJECTED": ("❌ Rejected", "#dc2626"),
        "FINALIZED": ("🏁 Finalized", "#0ea5e9"),
    }
    label, color = status_map.get(new_status.upper(), (new_status, "#64748b"))

    body = f"""
    <p>The disposal request for <strong>{vehicle_label}</strong> has been updated:</p>
    <p style="font-size:24px; color:{color}; font-weight:700;">{label}</p>
    {f'<p style="color:#334155;"><strong>Notes:</strong> {notes}</p>' if notes else ''}
    <p style="color:#64748b; font-size:14px;">
      Log in to FleetMX to view the full disposal record.
    </p>"""

    return send_email(EmailMessage(
        to_email=to_email,
        to_name=to_name,
        subject=f"[FleetMX] Disposal request {new_status.lower()} — {vehicle_label}",
        html_content=_base_html("Disposal Request Update", body),
        plain_text=(
            f"FleetMX Disposal Update\n\n"
            f"Disposal for {vehicle_label}: {new_status}."
            + (f"\nNotes: {notes}" if notes else "")
        ),
    ))
