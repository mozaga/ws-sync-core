#!/usr/bin/env python3
"""
Automated Provisioner for cron-job.org External Cloud Webhook.
Uses the official cron-job.org REST API (https://api.cron-job.org/jobs) to create
a 24/7 external cloud cron job that pings GitHub Actions workflow_dispatch
at :00 and :30 of every hour (Africa/Johannesburg timezone).
"""

import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from trigger_webhook import get_github_token, REPO, WORKFLOW_FILE, BRANCH


def provision_cronjob_org(cronjob_api_key: str) -> bool:
    github_pat = get_github_token()
    if not github_pat:
        print("❌ Could not retrieve GitHub token from keychain.")
        return False

    target_url = f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW_FILE}/dispatches"

    # cron-job.org REST API payload specification:
    # requestMethod: 1 = POST
    payload = {
        "job": {
            "url": target_url,
            "title": "Musa Job Radar - 30-Min GitHub Actions Trigger",
            "enabled": True,
            "saveResponses": True,
            "requestMethod": 1,
            "schedule": {
                "timezone": "Africa/Johannesburg",
                "expiresAt": 0,
                "hours": [-1],
                "mdays": [-1],
                "minutes": [0, 30],
                "months": [-1],
                "wdays": [-1],
            },
            "extendedData": {
                "headers": {
                    "Authorization": f"Bearer {github_pat}",
                    "Accept": "application/vnd.github+json",
                    "Content-Type": "application/json",
                    "User-Agent": "CronJobOrg-JobRadar-Trigger",
                },
                "body": json.dumps({"ref": BRANCH}),
            },
        }
    }

    api_url = "https://api.cron-job.org/jobs"
    headers = {
        "Authorization": f"Bearer {cronjob_api_key.strip()}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Musa-JobRadar-Setup/1.0",
    }

    req = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="PUT",
    )

    for use_unverified in [False, True]:
        try:
            ctx = ssl._create_unverified_context() if use_unverified else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                job_id = data.get("jobId")
                print(f"✅ External Cloud Webhook successfully created on cron-job.org! (Job ID: {job_id})")
                print(f"   Target: POST {target_url}")
                print("   Schedule: Every 30 minutes (:00 and :30 SAST, 24/7 in the cloud)")
                return True
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(f"❌ cron-job.org API returned HTTP {e.code}: {body}")
            return False
        except Exception as e:
            if not use_unverified:
                continue
            print(f"❌ Network error connecting to cron-job.org API: {e}")
            return False

    return False


if __name__ == "__main__":
    api_key = os.getenv("CRONJOB_API_KEY", "") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if not api_key:
        print("Usage: python3 setup_cronjob_org.py <YOUR_CRONJOB_ORG_API_KEY>")
        sys.exit(1)
    ok = provision_cronjob_org(api_key)
    sys.exit(0 if ok else 1)
