"""
Email Notification Dispatcher - Newsletter & Executive Digest.
Formats multi-opportunity curated newsletters and dispatches via Gmail SMTP.
Gracefully falls back to terminal previews when credentials are unset.
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
import logging
from config import SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, ALERT_RECIPIENT

logger = logging.getLogger(__name__)


def build_newsletter_content(jobs: list) -> tuple[str, str, str]:
    """
    Constructs an executive, newsletter-style digest from a batch of matched jobs.
    """
    count = len(jobs)
    top_score = max(j.get("match_score", 0) for j in jobs) if jobs else 0
    now_str = datetime.now().strftime("%d %b %Y, %H:%M")

    subject = f"📬 [Job Radar Digest] {count} New Qualified In-House {'Role' if count == 1 else 'Roles'} (Top: {top_score}%)"

    # Plain text version
    text_lines = [
        f"MUSA'S JOB RADAR DIGEST - {now_str}",
        "=" * 60,
        f"Found {count} new high-match, in-house permanent opportunity/ies.",
        "Filters: No Agencies | No Sales | Experienced (~2-5 yrs) | In-House Only",
        "=" * 60,
        ""
    ]

    for idx, j in enumerate(jobs, 1):
        text_lines.append(f"{idx}. {j.get('title')} @ {j.get('company')} ({j.get('match_score')}%)")
        text_lines.append(f"   Location: {j.get('location')}")
        text_lines.append(f"   Apply: {j.get('url')}")
        text_lines.append("   Why You Fit:")
        for tp in j.get("talking_points", []):
            text_lines.append(f"    - {tp}")
        text_lines.append("-" * 40)

    plain_text = "\n".join(text_lines)

    # HTML Newsletter formatting
    cards_html = []
    for j in jobs:
        score = j.get("match_score", 85)
        title = j.get("title", "Role")
        company = j.get("company", "Company")
        location = j.get("location", "South Africa / Remote")
        url = j.get("url", "#")
        talking_points = j.get("talking_points", [])
        strengths = j.get("matched_strengths", [])

        # Color badge by score tier
        badge_bg = "#10b981" if score >= 90 else "#2563eb"

        hours_ago = j.get("hours_ago", 0.0)
        if hours_ago <= 3.0:
            recency_badge = f'<div style="display: inline-block; background: #fee2e2; color: #b91c1c; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 800; text-transform: uppercase; margin-left: 6px;">🔥 Published <3h ago</div>'
        elif hours_ago <= 12.0:
            recency_badge = f'<div style="display: inline-block; background: #fef3c7; color: #b45309; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 700; margin-left: 6px;">⚡ Very Fresh ({int(hours_ago)}h ago)</div>'
        elif hours_ago <= 24.0:
            recency_badge = f'<div style="display: inline-block; background: #f1f5f9; color: #475569; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; margin-left: 6px;">🕒 {int(hours_ago)}h ago</div>'
        else:
            recency_badge = f'<div style="display: inline-block; background: #f1f5f9; color: #64748b; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; margin-left: 6px;">📅 {int(hours_ago/24)}d ago</div>'

        tp_html = "".join([f"<li style='margin-bottom: 6px; color: #334155; font-size: 13.5px; line-height: 1.45;'>{tp}</li>" for tp in talking_points])
        strengths_html = "".join([f"<span style='display:inline-block; background:#f1f5f9; color:#475569; padding:3px 8px; border-radius:6px; font-size:11.5px; font-weight:600; margin:2px 4px 2px 0;'>{s}</span>" for s in strengths])

        card = f"""
        <div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; margin-bottom: 24px; overflow: hidden; box-shadow: 0 2px 4px rgba(0,0,0,0.03);">
          <div style="padding: 18px 20px; border-bottom: 1px solid #f1f5f9;">
            <div style="margin-bottom: 8px;">
              <div style="display: inline-block; background: {badge_bg}; color: #ffffff; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;">
                {score}% Match
              </div>
              {recency_badge}
            </div>
            <h2 style="margin: 0 0 6px 0; font-size: 19px; font-weight: 700;">
              <a href="{url}" target="_blank" style="color: #0f172a; text-decoration: none;">{title}</a>
            </h2>
            <div style="font-size: 14px; color: #64748b; font-weight: 500;">
              <strong style="color: #1e293b;">{company}</strong> &bull; {location}
            </div>
          </div>
          
          <div style="padding: 18px 20px; background: #fafafa;">
            {f'<div style="margin-bottom: 14px;">{strengths_html}</div>' if strengths_html else ''}
            
            <div style="background: #ffffff; border-left: 3px solid #3b82f6; padding: 12px 14px; border-radius: 4px; margin-bottom: 16px;">
              <div style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: #1e293b; letter-spacing: 0.5px; margin-bottom: 6px;">
                💡 Why Your Profile Fits:
              </div>
              <ul style="margin: 0; padding-left: 18px;">
                {tp_html}
              </ul>
            </div>

            <!-- Bulletproof Email Button Table -->
            <table border="0" cellpadding="0" cellspacing="0" width="100%" style="border-collapse: separate; margin: 12px 0 6px 0;">
              <tr>
                <td align="center" bgcolor="#0f172a" style="border-radius: 6px; padding: 0;">
                  <a href="{url}" target="_blank" style="display: block; padding: 13px 20px; font-size: 14px; font-weight: 700; color: #ffffff !important; text-decoration: none; border-radius: 6px;">
                    🚀 Apply on Company Careers Page &rarr;
                  </a>
                </td>
              </tr>
            </table>

            <div style="text-align: center; margin-top: 8px; font-size: 11px; color: #94a3b8; word-break: break-all;">
              Or copy link: <a href="{url}" target="_blank" style="color: #2563eb; text-decoration: underline;">{url}</a>
            </div>
          </div>
        </div>
        """
        cards_html.append(card)

    all_cards = "\n".join(cards_html)

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f1f5f9; margin: 0; padding: 24px 12px; color: #0f172a; }}
        .container {{ max-width: 620px; margin: 0 auto; }}
        .header {{ background: #0f172a; border-radius: 12px 12px 0 0; padding: 28px 24px; color: #ffffff; }}
        .badge-bar {{ font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8; font-weight: 700; margin-bottom: 8px; }}
        .title {{ font-size: 24px; font-weight: 800; margin: 0 0 8px 0; letter-spacing: -0.5px; }}
        .subtitle {{ font-size: 13.5px; color: #cbd5e1; margin: 0; line-height: 1.5; }}
        .stats-grid {{ display: table; width: 100%; background: #1e293b; border-radius: 0 0 12px 12px; margin-bottom: 24px; }}
        .stat-cell {{ display: table-cell; padding: 12px 20px; width: 33.33%; border-right: 1px solid #334155; }}
        .stat-cell:last-child {{ border-right: none; }}
        .stat-num {{ font-size: 16px; font-weight: 800; color: #38bdf8; margin-bottom: 2px; }}
        .stat-label {{ font-size: 11px; color: #94a3b8; text-transform: uppercase; font-weight: 600; letter-spacing: 0.5px; }}
        .footer {{ text-align: center; font-size: 12px; color: #94a3b8; padding: 20px; }}
      </style>
    </head>
    <body>
      <div class="container">
        <!-- Header -->
        <div class="header">
          <div class="badge-bar">Intelligence Radar &bull; {now_str}</div>
          <h1 class="title">Opportunity Digest</h1>
          <p class="subtitle">
            Curated in-house roles calibrated for your 3+ years in analytics, strategy, and customer journey optimization.
          </p>
        </div>

        <!-- Metric Summary Bar -->
        <div class="stats-grid">
          <div class="stat-cell">
            <div class="stat-num">{count} New</div>
            <div class="stat-label">Qualified Roles</div>
          </div>
          <div class="stat-cell">
            <div class="stat-num">{top_score}%</div>
            <div class="stat-label">Top Relevance</div>
          </div>
          <div class="stat-cell">
            <div class="stat-num">In-House</div>
            <div class="stat-label">100% Non-Agency</div>
          </div>
        </div>

        <!-- Job Cards -->
        {all_cards}

        <!-- Footer -->
        <div class="footer">
          <p style="margin: 0 0 6px 0;"><strong>Musa's 30-Minute Job Radar</strong> &bull; Zero Sales &bull; Permanent Only</p>
          <p style="margin: 0; font-size: 11px; color: #cbd5e1;">Sent to {ALERT_RECIPIENT}</p>
        </div>
      </div>
    </body>
    </html>
    """
    return subject, plain_text, html


def send_digest_alert(jobs: list) -> bool:
    """
    Dispatches the newsletter digest containing newly discovered matches.
    """
    if not jobs:
        logger.info("No jobs to include in digest.")
        return True

    subject, plain_text, html = build_newsletter_content(jobs)

    if not SMTP_PASSWORD:
        print("\n" + "=" * 65)
        print("🔔 [SIMULATED NEWSLETTER DIGEST] (Set SMTP_PASSWORD to send to Gmail)")
        print(f"TO: {ALERT_RECIPIENT}")
        print(f"SUBJECT: {subject}")
        print("-" * 65)
        print(plain_text)
        print("=" * 65 + "\n")
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Job Radar Digest <{SMTP_USER}>"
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

        logger.info(f"Successfully emailed digest with {len(jobs)} jobs to {ALERT_RECIPIENT}")
        print(f"📬 Newsletter digest with {len(jobs)} jobs sent to {ALERT_RECIPIENT}!")
        return True
    except Exception as e:
        logger.error(f"Failed to dispatch digest email via SMTP: {e}")
        print(f"❌ Failed to dispatch digest email: {e}")
        return False
