"""
Main Orchestrator for Musa's Job Radar Bot.
Scans ATS boards & remote feeds, collects new matches, and delivers a curated newsletter digest.
"""

import time
import argparse
import logging
from datetime import datetime, timedelta
from config import TARGET_BOARDS
from database import init_db, is_job_seen, record_job, mark_notified, get_stats
from matcher import evaluate_job
from notifier import send_digest_alert
from fetchers.greenhouse import fetch_greenhouse_jobs
from fetchers.lever import fetch_lever_jobs
from fetchers.ashby import fetch_ashby_jobs
from fetchers.linkedin_sa import fetch_linkedin_sa_jobs
from fetchers.indeed_sa import fetch_indeed_sa_jobs
from fetchers.pnet import fetch_pnet_jobs
from fetchers.careerjunction import fetch_careerjunction_jobs
from fetchers.remote_feeds import (
    fetch_arbeitnow_jobs,
    fetch_remoteok_jobs,
    fetch_remotive_jobs,
    fetch_jobicy_jobs,
    fetch_weworkremotely_jobs,
    fetch_himalayas_jobs
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("JobRadar")


def is_office_hours_blackout() -> bool:
    """
    Checks if current South African Standard Time (SAST = UTC+2)
    falls within office hours: 07:30 AM to 17:00 PM on weekdays (Mon-Fri).
    Returns True if emails should be suppressed to maintain 100% office privacy.
    Weekends (Saturday & Sunday) run freely with zero suppression.
    """
    # SAST is UTC+2
    sast_now = datetime.utcnow() + timedelta(hours=2)

    # Weekends (Saturday=5, Sunday=6) never have office hours blackout
    if sast_now.weekday() in (5, 6):
        return False

    time_decimal = sast_now.hour + (sast_now.minute / 60.0)
    
    # Blackout window on weekdays: 07:30 (7.5) to 17:00 (17.0)
    if 7.5 <= time_decimal < 17.0:
        return True
    return False


def run_single_scan(dry_run: bool = False, force_send: bool = False):
    """
    Executes one complete pass over all targets and sends a curated digest.
    Suppresses email alerts during office hours (07:30 - 17:00 SAST).
    """
    logger.info("Starting job radar scan across Greenhouse, Lever, and Remote feeds...")
    all_jobs = []

    # 1. Scrape Greenhouse boards (Top SA scaleups + Global remote)
    for board in TARGET_BOARDS.get("greenhouse", []):
        try:
            jobs = fetch_greenhouse_jobs(board)
            all_jobs.extend(jobs)
        except Exception as e:
            logger.warning(f"Error fetching Greenhouse board '{board}': {e}")

    # 2. Scrape Lever boards
    for comp in TARGET_BOARDS.get("lever", []):
        try:
            jobs = fetch_lever_jobs(comp)
            all_jobs.extend(jobs)
        except Exception as e:
            logger.warning(f"Error fetching Lever board '{comp}': {e}")

    # 2B. Scrape Ashby boards
    for board in TARGET_BOARDS.get("ashby", []):
        try:
            jobs = fetch_ashby_jobs(board)
            all_jobs.extend(jobs)
        except Exception as e:
            logger.warning(f"Error fetching Ashby board '{board}': {e}")

    # 3. Scrape South African Job Portals (LinkedIn SA, Indeed SA, PNet, CareerJunction)
    try:
        all_jobs.extend(fetch_linkedin_sa_jobs())
    except Exception as e:
        logger.warning(f"Error fetching LinkedIn SA jobs: {e}")

    try:
        all_jobs.extend(fetch_indeed_sa_jobs())
    except Exception as e:
        logger.warning(f"Error fetching Indeed SA jobs: {e}")

    try:
        all_jobs.extend(fetch_pnet_jobs())
    except Exception as e:
        logger.warning(f"Error fetching PNet SA jobs: {e}")

    try:
        all_jobs.extend(fetch_careerjunction_jobs())
    except Exception as e:
        logger.warning(f"Error fetching CareerJunction SA jobs: {e}")

    # 4. Scrape Public Remote feeds
    try:
        all_jobs.extend(fetch_weworkremotely_jobs())
        all_jobs.extend(fetch_himalayas_jobs())
        all_jobs.extend(fetch_arbeitnow_jobs())
        all_jobs.extend(fetch_remoteok_jobs())
        all_jobs.extend(fetch_remotive_jobs())
        all_jobs.extend(fetch_jobicy_jobs())
    except Exception as e:
        logger.warning(f"Error fetching remote feeds: {e}")

    logger.info(f"Retrieved {len(all_jobs)} total live openings across all feeds.")

    # 4. Filter and Score
    newly_qualified_jobs = []
    seen_in_this_sweep = set()

    for job in all_jobs:
        job_id = job["id"]
        if job_id in seen_in_this_sweep:
            continue
        seen_in_this_sweep.add(job_id)

        # Skip if already evaluated/notified in previous sweeps (even across different job boards)
        if is_job_seen(job_id, job.get("company", ""), job.get("title", "")):
            continue

        evaluation = evaluate_job(
            title=job.get("title", ""),
            company=job.get("company", ""),
            location=job.get("location", ""),
            description=job.get("description", ""),
            published_at=job.get("published_at")
        )

        job["match_score"] = evaluation.get("match_score", 0)
        job["hours_ago"] = evaluation.get("hours_ago", 0.0)
        job["reason"] = evaluation.get("disqualify_reason", "")
        job["talking_points"] = evaluation.get("talking_points", [])
        job["matched_strengths"] = evaluation.get("matched_strengths", [])

        if evaluation["is_match"]:
            logger.info(f"🎯 NEW MATCH: {job['title']} @ {job['company']} ({job['match_score']}%)")
            newly_qualified_jobs.append(job)
        else:
            # Record non-matching job so we don't re-process it next cycle
            job["notified"] = 0
            record_job(job)

    # 5. Check Office Blackout Window (07:30 to 17:00 SAST) with Idea 4B: "New-New" (<90 mins) VIP Bypass
    in_blackout = is_office_hours_blackout() and not force_send

    if in_blackout:
        vip_new_drops = [j for j in newly_qualified_jobs if j.get("hours_ago", 99.0) <= 1.5]
        regular_daytime_jobs = [j for j in newly_qualified_jobs if j.get("hours_ago", 99.0) > 1.5]

        if regular_daytime_jobs:
            logger.info(
                f"🔒 Office hours blackout active (07:30 - 17:00 SAST). "
                f"Buffering {len(regular_daytime_jobs)} catch-up matches until 17:00."
            )
            for j in regular_daytime_jobs:
                j["notified"] = 0
                record_job(j)

        if not vip_new_drops:
            logger.info("🔒 Office hours blackout active. No <90m VIP drops this sweep. Silent mode.")
            return len(regular_daytime_jobs)

        logger.info(
            f"⚡ VIP NEW-NEW BYPASS: {len(vip_new_drops)} brand-new (<90m old) role(s) detected during office hours! "
            f"Dispatching discreet Workspace Sync alert immediately."
        )
        combined_to_send = vip_new_drops
    else:
        # Outside office hours: Gather any newly found jobs + any buffered daytime jobs
        from database import get_unnotified_matches
        buffered_jobs = get_unnotified_matches()

        # Merge newly qualified with buffered (avoiding duplicates)
        seen_ids = set()
        combined_to_send = []
        for j in newly_qualified_jobs + buffered_jobs:
            if j["id"] not in seen_ids:
                seen_ids.add(j["id"])
                combined_to_send.append(j)

    # 6. Dispatch Curated Digest if matches exist (Ultra-Fresh Sorted First & Company Diversity)
    if combined_to_send:
        # Sort so that freshest (<3h, <12h) and highest-scoring roles appear at the very top
        combined_to_send.sort(key=lambda x: (x.get("hours_ago", 999.0), -x.get("match_score", 0)))

        # Company Diversity Cap: Max 2 roles per company to prevent a single company from dominating
        diverse_jobs = []
        company_counts = {}
        for j in combined_to_send:
            comp_key = j.get("company", "").strip().lower()
            if company_counts.get(comp_key, 0) < 2:
                diverse_jobs.append(j)
                company_counts[comp_key] = company_counts.get(comp_key, 0) + 1

        logger.info(f"Sending off-hours newsletter digest with {len(diverse_jobs)} diverse jobs (capped at 2/company)...")
        if not dry_run:
            for j in diverse_jobs:
                record_job(j)

            send_digest_alert(diverse_jobs)

            for j in diverse_jobs:
                mark_notified(j["id"])
        else:
            print(f"[DRY-RUN] Would send newsletter digest for {len(diverse_jobs)} jobs.")
        return len(diverse_jobs)
    else:
        logger.info("No new qualified matches this sweep. Inbox kept clean.")
        return 0


def main():
    parser = argparse.ArgumentParser(description="Musa's Job Radar Bot")
    parser.add_argument("--once", action="store_true", help="Run a single scan and exit")
    parser.add_argument("--interval", type=int, default=30, help="Polling interval in minutes (default: 30)")
    parser.add_argument("--dry-run", action="store_true", help="Scan without sending emails or updating notifications")
    parser.add_argument("--force-send", action="store_true", help="Bypass office hours blackout filter (for testing)")
    parser.add_argument("--stats", action="store_true", help="Display current tracking database stats")
    args = parser.parse_args()

    init_db()

    if args.stats:
        stats = get_stats()
        print("\n--- JOB RADAR DATABASE STATS ---")
        print(f"Total Unique Postings Tracked: {stats['total_seen']}")
        print(f"Total High-Match Roles (>=70%): {stats['high_match']}")
        print(f"Total Alerts Dispatched: {stats['total_notified']}\n")
        return

    if args.once:
        run_single_scan(dry_run=args.dry_run, force_send=args.force_send)
    else:
        logger.info(f"Bot started in newsletter daemon mode. Polling every {args.interval} minutes.")
        while True:
            try:
                run_single_scan(dry_run=args.dry_run, force_send=args.force_send)
            except Exception as e:
                logger.error(f"Unexpected error during scan cycle: {e}")
            logger.info(f"Sleeping for {args.interval} minutes until next newsletter digest sweep...")
            time.sleep(args.interval * 60)


if __name__ == "__main__":
    main()
