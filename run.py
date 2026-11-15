"""
Main Orchestrator for Musa's Job Radar Bot.
Scans ATS boards & remote feeds, collects new matches, and delivers a curated newsletter digest.
"""

import time
import argparse
import logging
from config import TARGET_BOARDS
from database import init_db, is_job_seen, record_job, mark_notified, get_stats
from matcher import evaluate_job
from notifier import send_digest_alert
from fetchers.greenhouse import fetch_greenhouse_jobs
from fetchers.lever import fetch_lever_jobs
from fetchers.remote_feeds import fetch_arbeitnow_jobs, fetch_remoteok_jobs

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("JobRadar")


def run_single_scan(dry_run: bool = False):
    """
    Executes one complete pass over all targets and sends a curated digest.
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

    # 3. Scrape Public Remote feeds
    try:
        all_jobs.extend(fetch_arbeitnow_jobs())
        all_jobs.extend(fetch_remoteok_jobs())
    except Exception as e:
        logger.warning(f"Error fetching remote feeds: {e}")

    logger.info(f"Retrieved {len(all_jobs)} total live openings across all feeds.")

    # 4. Filter and Score
    newly_qualified_jobs = []

    for job in all_jobs:
        job_id = job["id"]

        # Skip if already evaluated and recorded in previous sweeps
        if is_job_seen(job_id):
            continue

        evaluation = evaluate_job(
            title=job.get("title", ""),
            company=job.get("company", ""),
            location=job.get("location", ""),
            description=job.get("description", "")
        )

        job["match_score"] = evaluation.get("match_score", 0)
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

    # 5. Dispatch Curated Digest if new matches exist
    if newly_qualified_jobs:
        logger.info(f"Sending newsletter digest with {len(newly_qualified_jobs)} newly discovered jobs...")
        if not dry_run:
            for j in newly_qualified_jobs:
                j["notified"] = 1
                record_job(j)

            send_digest_alert(newly_qualified_jobs)

            for j in newly_qualified_jobs:
                mark_notified(j["id"])
        else:
            print(f"[DRY-RUN] Would send newsletter digest for {len(newly_qualified_jobs)} jobs.")
    else:
        logger.info("No new qualified matches this sweep. Inbox kept clean.")

    return len(newly_qualified_jobs)


def main():
    parser = argparse.ArgumentParser(description="Musa's Job Radar Bot")
    parser.add_argument("--once", action="store_true", help="Run a single scan and exit")
    parser.add_argument("--interval", type=int, default=30, help="Polling interval in minutes (default: 30)")
    parser.add_argument("--dry-run", action="store_true", help="Scan without sending emails or updating notifications")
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
        run_single_scan(dry_run=args.dry_run)
    else:
        logger.info(f"Bot started in newsletter daemon mode. Polling every {args.interval} minutes.")
        while True:
            try:
                run_single_scan(dry_run=args.dry_run)
            except Exception as e:
                logger.error(f"Unexpected error during scan cycle: {e}")
            logger.info(f"Sleeping for {args.interval} minutes until next newsletter digest sweep...")
            time.sleep(args.interval * 60)


if __name__ == "__main__":
    main()
