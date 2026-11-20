#!/usr/bin/env python3
"""
External Webhook Trigger for Musa's Job Radar Bot.
Fires an authenticated POST request to GitHub's workflow_dispatch REST API
to immediately start the cloud scan on GitHub Actions (bypassing GitHub's free-tier cron throttling).
"""

import json
import os
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

REPO = "mozaga/job-radar"
WORKFLOW_FILE = "job_radar.yml"
BRANCH = "main"


def get_github_token() -> str:
    """Retrieves the GitHub PAT from environment or macOS git credential keychain."""
    env_token = os.getenv("GITHUB_TOKEN", "").strip()
    if env_token:
        return env_token

    try:
        proc = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            text=True,
            capture_output=True,
            timeout=5,
        )
        for line in proc.stdout.splitlines():
            if line.startswith("password="):
                return line.split("=", 1)[1].strip()
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Error reading git credential helper: {e}")

    return ""


def trigger_github_workflow() -> bool:
    """Fires the workflow_dispatch webhook to start a cloud sweep on GitHub Actions."""
    token = get_github_token()
    if not token:
        print(f"[{datetime.now().isoformat()}] ❌ No GitHub token found.")
        return False

    url = f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW_FILE}/dispatches"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "Musa-JobRadar-Webhook-Trigger/1.0",
    }
    payload = json.dumps({"ref": BRANCH}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")

    for use_unverified in [False, True]:
        try:
            ctx = ssl._create_unverified_context() if use_unverified else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                if resp.status in (200, 201, 204):
                    print(
                        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
                        f"✅ Webhook dispatched successfully (HTTP {resp.status}) -> GitHub Actions cloud sweep started!"
                    )
                    return True
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ❌ HTTP {e.code} from GitHub API: {body}")
            return False
        except Exception as e:
            if not use_unverified:
                continue
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ❌ Network error triggering webhook: {e}")
            return False

    return False


if __name__ == "__main__":
    ok = trigger_github_workflow()
    sys.exit(0 if ok else 1)
