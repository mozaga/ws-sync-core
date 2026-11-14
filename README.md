# Musa's Real-Time Job Radar Bot

An automated job hunting bot designed to alert you the instant matching roles go live, giving you a top-priority application window.

### Built Specifically For:
* **Target Roles (Wide Variety):** 
  * Product Management (Associate PM, Junior PM, Product Manager, Growth PM, Product Analyst, Product Operations)
  * Strategy & Operations (BizOps, Strategy Analyst, Commercial Strategy, Operations Specialist/Coordinator)
  * Data & Insights (Digital Analytics, Insights Analyst, Business Analyst, BI Analyst)
  * Customer Journey & Growth (Customer Journey Specialist, CX Analyst, Conversion/CRO)
  * In-House Campaign Operations & Brand/Communications Strategy
* **Experience Guardrail:** Strictly targets **experienced / mid-level** positions (~2–5 years).
  * ❌ **Zero Starter Roles:** Automatically drops `Junior`, `Jr`, `Entry-level`, `Graduate programme`, `Intern`, `Internship`, `Trainee`, and `Apprentice`.
  * ❌ **Zero Excessive Seniority:** Automatically drops any role requiring **6+ years** or executive titles (`VP`, `Director`, `Head of`, `Chief`).
* **Degree Compatibility:** Calibrated for your **Bachelor's in Strategic Communications**. Automatically eliminates rigid technical/credential gates (e.g. mandatory CA(SA), CFA, Actuarial, MBA/Master's/PhD, or strict Computer Science degree requirements).
* **Location Scope:** South Africa (Remote, Hybrid, On-site) + Global Remote (Worldwide / EMEA).
* **Strict Non-Negotiables:**
  * 🚫 **ZERO Sales roles** (no SDR, BDR, AE, inside sales, outbound sales, cold call, commission/quota).
  * 🚫 **ZERO Agencies** (no marketing, creative, digital, recruitment, or client-services agencies).
  * 🚫 **ZERO Freelance/Contract** for overseas roles (must be permanent / direct hire / EOR).

---

## 🚀 Quick Start (Zero External Dependencies)

This bot runs on standard Python 3 (zero `pip install` required).

### 1. Configure Email (Takes 60 seconds)
To receive instant emails in your Primary inbox:
1. Go to your [Google Account Security](https://myaccount.google.com/security).
2. Ensure **2-Step Verification** is turned ON.
3. Open [Google App Passwords](https://myaccount.google.com/apppasswords).
4. Create an app named `JobBot`.
5. Copy the generated 16-character code (e.g. `abcd efgh ijkl mnop`).
6. Set it as an environment variable or create a `.env` file:
   ```bash
   export SMTP_PASSWORD="your-16-char-code"
   ```
*(Note: If you run the bot without setting this password, it will run in **Safe Simulation Mode**, printing formatted email previews directly to your terminal).*

---

## 🏃 Running the Bot

### Run a Single Scan (Check what's open right now):
```bash
python3 run.py --once
```

### Run in Continuous Radar Mode (Polls every 10 minutes):
```bash
python3 run.py --interval 10
```

### Test Matching Logic:
```bash
python3 test_bot.py
```

### View Database Stats (Total seen, matches, alerts):
```bash
python3 run.py --stats
```

---

## 🛠 Customizing Your Target Radar

Open [config.py](file:///Users/tronixzar/.gemini/antigravity/scratch/Find%20Some%20Work/config.py):
* **Add new companies:** Add their Greenhouse token, Lever name, or Ashby slug into `TARGET_BOARDS`.
* **Add new roles or locations:** Update `TARGET_ROLE_PATTERNS` or `SA_LOCATION_KEYWORDS`.
