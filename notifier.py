"""
Email Notification Dispatcher - Discreet "Workspace Sync" Edition (Option C).
1. Uses a discreet lock-screen identity ('Workspace Sync', '[Sync] Pinned Notes / Archived Items')
   and a hidden preheader block so phone lock-screen notifications at work never reveal job hunting.
2. Splits the email body into two visual tiers:
   - Tier 1 (Top Hero): 📌 PINNED NOTES — NEW-NEW DROPS (Published < 3 Hours Ago)
   - Tier 2 (Below Fold): 🗂️ ARCHIVED ITEMS — RECENT CATCH-UP (3 to 48 Hours Old)
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
import logging
from config import SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, ALERT_RECIPIENT

logger = logging.getLogger(__name__)


def _render_job_card(j: dict, is_pinned_new: bool = False) -> str:
    score = j.get("match_score", 85)
    title = j.get("title", "Role")
    company = j.get("company", "Company")
    location = j.get("location", "Johannesburg, Gauteng")
    url = j.get("url", "#")
    talking_points = j.get("talking_points", [])
    strengths = j.get("matched_strengths", [])
    hours_ago = float(j.get("hours_ago", 0.0))

    badge_bg = "#10b981" if score >= 90 else "#2563eb"
    card_border = "2px solid #10b981" if is_pinned_new else "1px solid #e2e8f0"

    if hours_ago < 1.0:
        mins = max(5, int(hours_ago * 60))
        recency_badge = (
            f'<div style="display: inline-block; background: #fee2e2; color: #b91c1c; padding: 3px 10px; '
            f'border-radius: 12px; font-size: 11px; font-weight: 800; text-transform: uppercase; margin-left: 6px;">'
            f'🔥 Just Dropped ({mins}m ago)</div>'
        )
    elif hours_ago <= 3.0:
        recency_badge = (
            f'<div style="display: inline-block; background: #fee2e2; color: #b91c1c; padding: 3px 10px; '
            f'border-radius: 12px; font-size: 11px; font-weight: 800; text-transform: uppercase; margin-left: 6px;">'
            f'🔥 New-New ({round(hours_ago, 1)}h ago)</div>'
        )
    elif hours_ago <= 12.0:
        recency_badge = (
            f'<div style="display: inline-block; background: #fef3c7; color: #b45309; padding: 3px 10px; '
            f'border-radius: 12px; font-size: 11px; font-weight: 700; margin-left: 6px;">'
            f'⚡ Fresh ({int(hours_ago)}h ago)</div>'
        )
    elif hours_ago <= 24.0:
        recency_badge = (
            f'<div style="display: inline-block; background: #f1f5f9; color: #475569; padding: 3px 10px; '
            f'border-radius: 12px; font-size: 11px; font-weight: 600; margin-left: 6px;">'
            f'🕒 {int(hours_ago)}h ago</div>'
        )
    else:
        recency_badge = (
            f'<div style="display: inline-block; background: #f1f5f9; color: #64748b; padding: 3px 10px; '
            f'border-radius: 12px; font-size: 11px; font-weight: 600; margin-left: 6px;">'
            f'📅 {int(hours_ago / 24)}d ago</div>'
        )

    tp_html = "".join(
        [f"<li style='margin-bottom: 6px; color: #334155; font-size: 13.5px; line-height: 1.45;'>{tp}</li>" for tp in talking_points]
    )
    strengths_html = "".join(
        [
            f"<span style='display:inline-block; background:#f1f5f9; color:#475569; padding:3px 8px; "
            f"border-radius:6px; font-size:11.5px; font-weight:600; margin:2px 4px 2px 0;'>{s}</span>"
            for s in strengths
        ]
    )

    return f"""
    <div style="background: #ffffff; border: {card_border}; border-radius: 10px; margin-bottom: 22px; overflow: hidden; box-shadow: 0 2px 4px rgba(0,0,0,0.03);">
      <div style="padding: 18px 20px; border-bottom: 1px solid #f1f5f9;">
        <div style="margin-bottom: 8px;">
          <div style="display: inline-block; background: {badge_bg}; color: #ffffff; padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;">
            Ref #{score}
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
            💡 Key Alignment Notes:
          </div>
          <ul style="margin: 0; padding-left: 18px;">
            {tp_html}
          </ul>
        </div>

        <table border="0" cellpadding="0" cellspacing="0" width="100%" style="border-collapse: separate; margin: 12px 0 6px 0;">
          <tr>
            <td align="center" bgcolor="#0f172a" style="border-radius: 6px; padding: 0;">
              <a href="{url}" target="_blank" style="display: block; padding: 13px 20px; font-size: 14px; font-weight: 700; color: #ffffff !important; text-decoration: none; border-radius: 6px;">
                Open Direct Reference Link &rarr;
              </a>
            </td>
          </tr>
        </table>

        <div style="text-align: center; margin-top: 8px; font-size: 11px; color: #94a3b8; word-break: break-all;">
          Direct URL: <a href="{url}" target="_blank" style="color: #2563eb; text-decoration: underline;">{url}</a>
        </div>
      </div>
    </div>
    """


def build_newsletter_content(jobs: list) -> tuple[str, str, str]:
    """
    Constructs a discreet 'Workspace Sync' digest with a two-tier layout:
    - Pinned Notes (<3h old New-New drops) at the very top
    - Archived Items (3-48h Recent Catch-Up) below the fold
    """
    count = len(jobs)
    top_score = max(j.get("match_score", 0) for j in jobs) if jobs else 0
    now_dt = datetime.now()
    now_str = now_dt.strftime("%d %b %Y, %H:%M")
    date_short = now_dt.strftime("%d %b")

    # Separate into Tier 1: Pinned Notes (New-New <= 3.0h) and Tier 2: Archived Items (> 3.0h)
    pinned_jobs = [j for j in jobs if float(j.get("hours_ago", 0.0)) <= 3.0]
    archived_jobs = [j for j in jobs if float(j.get("hours_ago", 0.0)) > 3.0]

    pinned_count = len(pinned_jobs)
    archived_count = len(archived_jobs)

    # Discreet Option C Subject Line with Secret Code:
    # "Pinned Notes" = New-New (<3h) drops | "Archived Items" = Catch-up (3-48h) roles | "Ref #XX" = Top Match Score
    if pinned_count > 0 and archived_count > 0:
        subject = (
            f"[Sync] {pinned_count} Pinned {'Note' if pinned_count == 1 else 'Notes'} + "
            f"{archived_count} Archived {'Item' if archived_count == 1 else 'Items'} Updated — Ref #{top_score} ({date_short})"
        )
    elif pinned_count > 0:
        subject = (
            f"[Sync] {pinned_count} Pinned {'Note' if pinned_count == 1 else 'Notes'} Updated — Ref #{top_score} ({date_short})"
        )
    else:
        subject = (
            f"[Sync] {archived_count} Archived {'Item' if archived_count == 1 else 'Items'} Backed Up — Ref #{top_score} ({date_short})"
        )

    # Discreet lock-screen preheader text (first 160 chars shown on phone notification banners)
    stealth_preheader = (
        "Automated cloud workspace sync complete. Your latest saved bookmarks, "
        "project references, and reading notes are up to date."
    )

    # Plain text version (starts with stealth preheader so plain-text notifications are also 100% discreet)
    text_lines = [
        stealth_preheader,
        f"WORKSPACE CLOUD SYNC - {now_str}",
        "=" * 60,
        f"Synced {pinned_count} Pinned Note(s) (<3h) and {archived_count} Archived Item(s) (Ref #{top_score}).",
        "=" * 60,
        "",
    ]

    for idx, j in enumerate(pinned_jobs + archived_jobs, 1):
        tier_tag = "[PINNED <3h]" if float(j.get("hours_ago", 0.0)) <= 3.0 else "[ARCHIVED]"
        text_lines.append(f"{idx}. {tier_tag} {j.get('title')} @ {j.get('company')} (Ref #{j.get('match_score')})")
        text_lines.append(f"   Location: {j.get('location')}")
        text_lines.append(f"   Link: {j.get('url')}")
        for tp in j.get("talking_points", []):
            text_lines.append(f"    - {tp}")
        text_lines.append("-" * 40)

    plain_text = "\n".join(text_lines)

    # Build Tier 1 (Pinned Notes <3h) HTML Section
    sections_html = []
    if pinned_jobs:
        pinned_cards = "\n".join([_render_job_card(j, is_pinned_new=True) for j in pinned_jobs])
        sections_html.append(f"""
        <div style="margin-bottom: 28px;">
          <div style="background: #065f46; color: #ffffff; padding: 10px 16px; border-radius: 8px; font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.8px; margin-bottom: 14px;">
            📌 Pinned Notes &bull; Priority New-New Drops (&lt;3 Hours Old — Apply First)
          </div>
          {pinned_cards}
        </div>
        """)

    # Build Tier 2 (Archived Items 3-48h) HTML Section
    if archived_jobs:
        archived_cards = "\n".join([_render_job_card(j, is_pinned_new=False) for j in archived_jobs])
        sections_html.append(f"""
        <div style="margin-bottom: 24px;">
          <div style="background: #334155; color: #f8fafc; padding: 10px 16px; border-radius: 8px; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.8px; margin-bottom: 14px;">
            🗂️ Archived Items &bull; Recent Catch-Up (3 to 48 Hours Old)
          </div>
          {archived_cards}
        </div>
        """)

    all_sections = "\n".join(sections_html)
    # Invisible preheader padding so Gmail notification banners never show text past stealth_preheader
    preheader_padding = "&zwnj;&nbsp;" * 90

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f1f5f9; margin: 0; padding: 24px 12px; color: #0f172a; }}
        .container {{ max-width: 620px; margin: 0 auto; }}
        .header {{ background: #0f172a; border-radius: 12px 12px 0 0; padding: 26px 24px; color: #ffffff; }}
        .badge-bar {{ font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8; font-weight: 700; margin-bottom: 8px; }}
        .title {{ font-size: 22px; font-weight: 800; margin: 0 0 8px 0; letter-spacing: -0.5px; }}
        .subtitle {{ font-size: 13px; color: #cbd5e1; margin: 0; line-height: 1.5; }}
        .stats-grid {{ display: table; width: 100%; background: #1e293b; border-radius: 0 0 12px 12px; margin-bottom: 24px; }}
        .stat-cell {{ display: table-cell; padding: 12px 18px; width: 33.33%; border-right: 1px solid #334155; }}
        .stat-cell:last-child {{ border-right: none; }}
        .stat-num {{ font-size: 15px; font-weight: 800; color: #38bdf8; margin-bottom: 2px; }}
        .stat-label {{ font-size: 10.5px; color: #94a3b8; text-transform: uppercase; font-weight: 600; letter-spacing: 0.5px; }}
        .footer {{ text-align: center; font-size: 12px; color: #94a3b8; padding: 20px; }}
      </style>
    </head>
    <body>
      <!-- Discreet Lock-Screen Preheader Shield -->
      <div style="display: none; max-height: 0px; overflow: hidden; mso-hide: all;">
        {stealth_preheader}{preheader_padding}
      </div>

      <div class="container">
        <!-- Discreet Header -->
        <div class="header">
          <div class="badge-bar">Workspace Cloud Sync &bull; {now_str}</div>
          <h1 class="title">Synced Reference Notes</h1>
          <p class="subtitle">
            {stealth_preheader}
          </p>
        </div>

        <!-- Metric Summary Bar -->
        <div class="stats-grid">
          <div class="stat-cell">
            <div class="stat-num">{pinned_count} Pinned</div>
            <div class="stat-label">Priority (&lt;3h)</div>
          </div>
          <div class="stat-cell">
            <div class="stat-num">{archived_count} Archived</div>
            <div class="stat-label">Catch-Up (3-48h)</div>
          </div>
          <div class="stat-cell">
            <div class="stat-num">Ref #{top_score}</div>
            <div class="stat-label">Top Index</div>
          </div>
        </div>

        <!-- Tiered Sections -->
        {all_sections}

        <!-- Footer -->
        <div class="footer">
          <p style="margin: 0 0 6px 0;"><strong>Automated Workspace Sync</strong> &bull; {count} Total Items</p>
          <p style="margin: 0; font-size: 11px; color: #cbd5e1;">Synced for {ALERT_RECIPIENT}</p>
        </div>
      </div>
    </body>
    </html>
    """
    return subject, plain_text, html


def send_digest_alert(jobs: list) -> bool:
    """
    Dispatches the discreet Workspace Sync digest via Gmail SMTP.
    """
    if not jobs:
        logger.info("No jobs to include in digest.")
        return True

    subject, plain_text, html = build_newsletter_content(jobs)

    if not SMTP_PASSWORD:
        print("\n" + "=" * 65)
        print("🔔 [SIMULATED WORKSPACE SYNC DIGEST] (Set SMTP_PASSWORD to send to Gmail)")
        print(f"TO: {ALERT_RECIPIENT}")
        print(f"SUBJECT: {subject}")
        print("-" * 65)
        print(plain_text)
        print("=" * 65 + "\n")
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Workspace Sync <{SMTP_USER}>"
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

        logger.info(f"Successfully emailed Workspace Sync digest with {len(jobs)} jobs to {ALERT_RECIPIENT}")
        print(f"📬 Workspace Sync digest with {len(jobs)} jobs sent to {ALERT_RECIPIENT}!")
        return True
    except Exception as e:
        logger.error(f"Failed to dispatch digest email via SMTP: {e}")
        print(f"❌ Failed to dispatch digest email: {e}")
        return False
