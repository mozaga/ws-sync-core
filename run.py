"""
Main Orchestrator for Workspace Sync Core (ws-sync-core).
Concurrently scans feed endpoints, deduplicates items, and dispatches workspace sync digests.
"""

import time
import argparse
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from config import TARGET_BOARDS
from database import init_db, is_job_seen, is_job_notified_in_db, are_same_job, record_job, mark_notified, get_stats
from matcher import evaluate_job
from notifier import send_digest_alert
from fetchers.greenhouse import fetch_greenhouse_jobs
from fetchers.lever import fetch_lever_jobs
from fetchers.ashby import fetch_ashby_jobs
from fetchers.workday import fetch_workday_jobs
from fetchers.linkedin_sa import fetch_linkedin_sa_jobs
from fetchers.indeed_sa import fetch_indeed_sa_jobs
from fetchers.pnet import fetch_pnet_jobs
from fetchers.careerjunction import fetch_careerjunction_jobs
from fetchers.myjobmag_sa import fetch_myjobmag_sa_jobs
from fetchers.bizcommunity import fetch_bizcommunity_jobs
from fetchers.simplify_sa import fetch_simplify_sa_jobs
from fetchers.sa_enterprises import fetch_sa_enterprise_jobs
from fetchers.linkedin_posts import fetch_linkedin_posts_jobs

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
    Executes one complete pass over all targets concurrently and sends a curated digest.
    Suppresses non-VIP alerts during office hours (07:30 - 17:00 SAST).
    """
    logger.info("Starting concurrent workspace sync across all feeds...")
    all_jobs = []

    tasks = []
    with ThreadPoolExecutor(max_workers=6) as executor:
        for board in TARGET_BOARDS.get("greenhouse", []):
            tasks.append(executor.submit(fetch_greenhouse_jobs, board))
        for comp in TARGET_BOARDS.get("lever", []):
            tasks.append(executor.submit(fetch_lever_jobs, comp))
        for board in TARGET_BOARDS.get("ashby", []):
            tasks.append(executor.submit(fetch_ashby_jobs, board))
        tasks.append(executor.submit(fetch_workday_jobs))

        tasks.append(executor.submit(fetch_linkedin_sa_jobs))
        tasks.append(executor.submit(fetch_indeed_sa_jobs))
        tasks.append(executor.submit(fetch_pnet_jobs))
        tasks.append(executor.submit(fetch_careerjunction_jobs))
        tasks.append(executor.submit(fetch_myjobmag_sa_jobs))
        tasks.append(executor.submit(fetch_bizcommunity_jobs))
        tasks.append(executor.submit(fetch_simplify_sa_jobs))
        tasks.append(executor.submit(fetch_sa_enterprise_jobs))
        tasks.append(executor.submit(fetch_linkedin_posts_jobs))

        for future in as_completed(tasks):
            try:
                res = future.result()
                if res:
                    all_jobs.extend(res)
            except Exception as e:
                logger.warning(f"Error in feed worker: {e}")

    logger.info(f"Retrieved {len(all_jobs)} total live items across all feeds.")

    # Prioritize direct corporate career portals over job-board aggregators so when the same
    # role appears on both a company's direct ATS and LinkedIn/Indeed/PNet in the same sweep,
    # the direct employer apply link wins and the syndicated repost is deduplicated away.
    def _source_priority(job: dict) -> int:
        src = (job.get("source") or "").lower()
        if src.startswith(("direct:", "workday:", "greenhouse:", "lever:", "ashby:")) or src == "simplifysa":
            return 0
        if src == "bizcommunity":
            return 1
        return 2

    all_jobs.sort(key=_source_priority)

    # 4. Filter and Score (with within-sweep cross-board & URL deduplication)
    newly_qualified_jobs = []
    seen_in_this_sweep = set()
    seen_urls_in_this_sweep = set()
    seen_pairs_in_this_sweep = []

    for job in all_jobs:
        job_id = job["id"]
        j_comp = job.get("company", "")
        j_title = job.get("title", "")
        j_url_key = (job.get("url") or "").split("?")[0].rstrip("/").lower()

        if job_id in seen_in_this_sweep or (j_url_key and j_url_key in seen_urls_in_this_sweep):
            continue
        if any(are_same_job(j_comp, j_title, sc, st, b_notified=True) for sc, st in seen_pairs_in_this_sweep):
            continue
        seen_in_this_sweep.add(job_id)
        if j_url_key:
            seen_urls_in_this_sweep.add(j_url_key)

        # Skip if already evaluated/notified in previous sweeps (even across different job boards)
        if is_job_seen(job_id, j_comp, j_title):
            continue

        evaluation = evaluate_job(
            title=j_title,
            company=j_comp,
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
            seen_pairs_in_this_sweep.append((j_comp, j_title))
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

        # Merge newly qualified with buffered (avoiding cross-board & fuzzy duplicates)
        seen_ids = set()
        seen_pairs = []
        combined_to_send = []
        for j in newly_qualified_jobs + buffered_jobs:
            if j["id"] in seen_ids:
                continue
            if any(are_same_job(j.get("company", ""), j.get("title", ""), sc, st, b_notified=True) for sc, st in seen_pairs):
                continue
            seen_ids.add(j["id"])
            seen_pairs.append((j.get("company", ""), j.get("title", "")))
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

        # Pre-dispatch fresh check against latest origin/main jobs.db to guarantee
        # zero duplicate emails if an overlapping schedule/webhook run just sent these jobs minutes ago!
        if not dry_run:
            diverse_jobs = _filter_already_notified_on_remote(diverse_jobs)
            if not diverse_jobs:
                logger.info("All candidate jobs were already notified by a recent overlapping run. Skipping duplicate email.")
                return 0

        logger.info(f"Sending off-hours newsletter digest with {len(diverse_jobs)} diverse jobs (capped at 2/company)...")
        if not dry_run:
            for j in diverse_jobs:
                record_job(j)

            sent_ok = send_digest_alert(diverse_jobs)

            if sent_ok:
                for j in diverse_jobs:
                    mark_notified(j["id"])
        else:
            print(f"[DRY-RUN] Would send newsletter digest for {len(diverse_jobs)} jobs.")
        return len(diverse_jobs)
    else:
        logger.info("No new qualified matches this sweep. Inbox kept clean.")
        return 0


def _refresh_db_from_git():
    """
    When running inside GitHub Actions (GITHUB_ACTIONS=true), pulls the very latest
    jobs.db from origin/main BEFORE scanning so that if a scheduled run and webhook run
    queued minutes apart, actions/checkout@v4's pinned github.sha never causes a stale DB
    re-send of jobs that were just emailed a few minutes earlier.
    """
    import os
    import subprocess
    from config import DB_PATH

    if os.getenv("GITHUB_ACTIONS") != "true":
        return

    try:
        subprocess.run(["git", "fetch", "origin", "main"], check=False)
        res = subprocess.run(["git", "checkout", "origin/main", "--", DB_PATH], check=False)
        if res.returncode == 0:
            logger.info("Git DB Refresh: Loaded latest jobs.db from origin/main before scan.")
    except Exception as e:
        logger.warning(f"Git DB Refresh warning: {e}")


def _filter_already_notified_on_remote(candidate_jobs: list) -> list:
    """
    Final race-condition guard right before sending an email in GitHub Actions:
    fetches origin/main's jobs.db into /tmp/remote_latest_jobs.db and drops any job
    that was already marked notified=1 by an overlapping run during this sweep.
    """
    import os
    import subprocess
    from config import DB_PATH

    if os.getenv("GITHUB_ACTIONS") != "true" or not candidate_jobs:
        return candidate_jobs

    tmp_remote_db = "/tmp/remote_latest_jobs.db"
    try:
        subprocess.run(["git", "fetch", "origin", "main"], check=False)
        show_res = subprocess.run(["git", "show", f"origin/main:{DB_PATH}"], capture_output=True)
        if show_res.returncode != 0 or not show_res.stdout:
            return candidate_jobs

        with open(tmp_remote_db, "wb") as f:
            f.write(show_res.stdout)

        fresh_jobs = []
        for j in candidate_jobs:
            if is_job_notified_in_db(j["id"], j.get("company", ""), j.get("title", ""), tmp_remote_db):
                logger.info(f"🛡️ Duplicate Guard: Skipping '{j.get('title')} @ {j.get('company')}' (already notified on origin/main).")
                continue
            fresh_jobs.append(j)
        return fresh_jobs
    except Exception as e:
        logger.warning(f"Remote duplicate check warning: {e}")
        return candidate_jobs


def _sync_seen_db_to_git():
    """
    When running inside GitHub Actions (GITHUB_ACTIONS=true), merges any new seen_jobs rows
    that a concurrent scheduled/webhook run may have pushed to origin/main while this sweep ran,
    commits jobs.db, and pushes cleanly so Step 5 ('Persist Seen Jobs Database') never fails
    with a non-fast-forward or unstaged-changes rebase error.
    """
    import os
    import shutil
    import sqlite3
    import subprocess
    from config import DB_PATH

    if os.getenv("GITHUB_ACTIONS") != "true":
        return

    try:
        subprocess.run(["git", "config", "--local", "user.email", "github-actions[bot]@users.noreply.github.com"], check=False)
        subprocess.run(["git", "config", "--local", "user.name", "github-actions[bot]"], check=False)

        for _ in range(3):
            shutil.copyfile(DB_PATH, "/tmp/local_jobs_backup.db")
            subprocess.run(["git", "fetch", "origin", "main"], check=False)
            subprocess.run(["git", "reset", "--hard", "origin/main"], check=False)

            # Merge all rows from our sweep's local_jobs_backup.db into the latest origin/main jobs.db
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("ATTACH DATABASE '/tmp/local_jobs_backup.db' AS local_sweep")
            cur.execute("""
                INSERT OR IGNORE INTO seen_jobs (id, company, title, location, url, source, match_score, reason, notified, discovered_at)
                SELECT id, company, title, location, url, source, match_score, reason, notified, discovered_at
                FROM local_sweep.seen_jobs
            """)
            cur.execute("""
                UPDATE seen_jobs
                SET notified = 1
                WHERE id IN (SELECT id FROM local_sweep.seen_jobs WHERE notified = 1)
            """)
            conn.commit()
            cur.execute("DETACH DATABASE local_sweep")
            conn.close()

            subprocess.run(["git", "add", DB_PATH], check=False)
            diff = subprocess.run(["git", "diff-index", "--quiet", "HEAD", "--"])
            if diff.returncode == 0:
                logger.info("Git DB Sync: jobs.db already up to date with origin/main.")
                return

            subprocess.run(["git", "commit", "-m", "Update seen jobs database [skip ci]"], check=False)
            push_res = subprocess.run(["git", "push", "origin", "HEAD:main"])
            if push_res.returncode == 0:
                logger.info("Git DB Sync: Cleanly merged and pushed jobs.db to origin/main.")
                return
            time.sleep(2.0)
    except Exception as e:
        logger.warning(f"Git DB Sync warning: {e}")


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
        if not args.dry_run:
            _refresh_db_from_git()
        run_single_scan(dry_run=args.dry_run, force_send=args.force_send)
        if not args.dry_run:
            _sync_seen_db_to_git()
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
