"""
Email Notification Dispatcher.
Formats high-priority alert emails and sends them via Gmail SMTP.
Gracefully falls back to rich console output when SMTP credentials are not yet configured.
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
from config import SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, ALERT_RECIPIENT

logger = logging.getLogger(__name__)


def build_email_content(job: dict) -> tuple[str, str, str]:
    """
    Constructs subject line, plain text body, and responsive HTML body.
    """
    company = job.get("company", "Company")
    title = job.get("title", "Role")
    score = job.get("match_score", 85)
    location = job.get("location", "South Africa / Remote")
    url = job.get("url", "#")
    talking_points = job.get("talking_points", [])
    strengths = job.get("matched_strengths", [])

    subject = f"🎯 [{score}% Match] {title} @ {company}"

    # Plain text version
    text_lines = [
        f"NEW JOB ALERT: {title} at {company}",
        f"Match Score: {score}%",
        f"Location: {location}",
        f"Direct Link: {url}",
        "",
        "WHY YOUR RESUME FITS:",
    ]
    for tp in talking_points:
        text_lines.append(f" - {tp}")
    text_lines.append("")
    text_lines.append("APPLY FAST: Open roles receive 80% of human views in the first 2-3 hours.")
    plain_text = "\n".join(text_lines)

    # HTML formatted email
    tp_html = "".join([f"<li style='margin-bottom: 8px;'>{tp}</li>" for tp in talking_points])
    strengths_html = "".join([f"<span style='display:inline-block; background:#e0f2fe; color:#0369a1; padding:4px 10px; border-radius:12px; font-size:12px; margin:2px 4px 2px 0;'>{s}</span>" for s in strengths])

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 20px; color: #1e293b; }}
        .card {{ max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05); }}
        .header {{ background: #0f172a; padding: 24px; color: #ffffff; }}
        .score-badge {{ background: #10b981; color: #ffffff; padding: 4px 12px; border-radius: 20px; font-size: 13px; font-weight: 700; display: inline-block; margin-bottom: 12px; }}
        .title {{ font-size: 22px; font-weight: 700; margin: 0 0 6px 0; color: #ffffff; }}
        .company {{ font-size: 16px; color: #94a3b8; margin: 0; }}
        .body {{ padding: 24px; }}
        .meta-row {{ margin-bottom: 16px; font-size: 14px; color: #475569; }}
        .btn {{ display: block; text-align: center; background: #2563eb; color: #ffffff !important; padding: 14px 24px; border-radius: 8px; font-size: 16px; font-weight: 600; text-decoration: none; margin: 24px 0 16px 0; }}
        .tips {{ background: #f1f5f9; border-left: 4px solid #3b82f6; padding: 16px; border-radius: 4px; margin-top: 20px; }}
        .tips-title {{ font-size: 14px; font-weight: 700; color: #1e293b; margin-bottom: 8px; }}
        ul {{ margin: 0; padding-left: 20px; font-size: 14px; line-height: 1.5; color: #334155; }}
      </style>
    </head>
    <body>
      <div class="card">
        <div class="header">
          <div class="score-badge">{score}% Match Score</div>
          <h1 class="title">{title}</h1>
          <p class="company">{company} &bull; {location}</p>
        </div>
        <div class="body">
          <div class="meta-row">
            <strong>Matched Strengths:</strong><br>
            <div style="margin-top: 6px;">{strengths_html if strengths_html else '<span>Product & Strategy Match</span>'}</div>
          </div>

          <div class="tips">
            <div class="tips-title">💡 Why Musa Fits This Role:</div>
            <ul>
              {tp_html}
            </ul>
          </div>

          <a href="{url}" target="_blank" class="btn">🚀 Apply Now (Direct Application Link)</a>

          <p style="font-size: 12px; color: #94a3b8; text-align: center; margin: 0;">
            Sent by Musa's Job Radar Bot &bull; Filtered for In-House & Permanent Roles
          </p>
        </div>
      </div>
    </body>
    </html>
    """
    return subject, plain_text, html


def send_job_alert(job: dict) -> bool:
    """
    Sends the job alert to Musa's email.
    If SMTP_PASSWORD is not configured, logs the alert formatted to the console.
    """
    subject, plain_text, html = build_email_content(job)

    if not SMTP_PASSWORD:
        # Fallback console display
        print("\n" + "=" * 65)
        print("🔔 [SIMULATED EMAIL ALERT] (Set SMTP_PASSWORD to send to Gmail)")
        print(f"TO: {ALERT_RECIPIENT}")
        print(f"SUBJECT: {subject}")
        print("-" * 65)
        print(plain_text)
        print("=" * 65 + "\n")
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Job Radar <{SMTP_USER}>"
        msg["To"] = ALERT_RECIPIENT

        part1 = MIMEText(plain_text, "plain")
        part2 = MIMEText(html, "html")
        msg.attach(part1)
        msg.attach(part2)

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, ALERT_RECIPIENT, msg.as_string())

        logger.info(f"Successfully emailed alert for '{job.get('title')}' at {job.get('company')}")
        print(f"✉️  Email alert sent to {ALERT_RECIPIENT}: {job.get('title')} @ {job.get('company')}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email via SMTP: {e}")
        print(f"❌ Failed to dispatch email: {e}")
        return False
