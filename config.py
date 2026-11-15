"""
Configuration settings for Job Radar Bot.
Tailored for Musa Mdlalose:
- Target: Product Management (APM, PM, Growth PM, Product Analyst) & Strategy / Operations
- Location: South Africa (Remote, Hybrid, On-site) & Global Remote (Permanent only)
- Strict Anti-Agency Filter
- Recipient: musamdlalose1999@gmail.com
"""

import os

# --- EMAIL NOTIFICATION SETTINGS ---
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "musawenkosim19@gmail.com")
# 16-character Google App Password (generated in Google Account > Security > App Passwords)
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
ALERT_RECIPIENT = os.getenv("ALERT_RECIPIENT", "musawenkosim19@gmail.com")

# --- DATABASE SETTINGS ---
DB_PATH = os.getenv("DB_PATH", "jobs.db")

# --- MATCHING CRITERIA ---

# Target Role Title Keywords - Mid-Level & Experienced Roles (No Starter/Junior Roles)
# Product, Strategy, Operations, Analytics, Customer Journey, Campaign & Project Management
TARGET_ROLE_PATTERNS = [
    # 1. Product Track (Standard / Mid-Level)
    r"\bproduct manager\b",
    r"\bgrowth product manager\b",
    r"\bproduct owner\b",
    r"\bproduct analyst\b",
    r"\bproduct operations\b",
    r"\btechnical product manager\b",
    
    # 2. Strategy & Operations Track
    r"\bstrategy\b.*\banalyst\b",
    r"\bbusiness strategy\b",
    r"\bcommercial strategy\b",
    r"\bstrategy and operations\b",
    r"\bstrategy & operations\b",
    r"\bbizops\b",
    r"\bbusiness operations\b",
    r"\bgrowth strategist\b",
    r"\bgrowth analyst\b",
    r"\boperations analyst\b",
    r"\boperations specialist\b",
    r"\boperations coordinator\b",
    
    # 3. Analytics, Insights & Business Analysis Track
    r"\bdata analyst\b",
    r"\bdigital analytics\b",
    r"\binsights analyst\b",
    r"\bbusiness analyst\b",
    r"\bbi analyst\b",
    r"\bperformance analyst\b",
    r"\bcommercial analyst\b",
    
    # 4. Customer Journey, Experience & In-House Campaigns
    r"\bcustomer journey\b",
    r"\bcustomer experience analyst\b",
    r"\bcx analyst\b",
    r"\bconversion rate optimization\b",
    r"\bcro specialist\b",
    r"\bin-house campaign manager\b",
    r"\bcampaign manager\b",
    r"\bcampaign specialist\b",
    r"\bproject coordinator\b",
    r"\bproject manager\b",
    r"\bcommunications strategist\b",
    r"\bbrand strategist\b",
]

# Roles that are too senior/executive OR starter/junior (Strictly Disqualified)
DISQUALIFIED_ROLE_PATTERNS = [
    # Senior / Executive / Leadership
    r"\bvp\b",
    r"\bvice president\b",
    r"\bdirector\b",
    r"\bhead of\b",
    r"\bchief\b",
    r"\bprincipal\b",
    r"\barchitect\b",
    r"\blead\b.*\bengineer\b",
    
    # Starter / Junior / Entry-Level / Student (Zero Starter Roles)
    r"\bjunior\b",
    r"\bjr\.?\b",
    r"\bentry\s*level\b",
    r"\bentry-level\b",
    r"\bgraduate\b",
    r"\bgrad\b",
    r"\bintern\b",
    r"\binternship\b",
    r"\btrainee\b",
    r"\btraineeship\b",
    r"\bapprenticeship\b",
    r"\bapprentice\b",
    r"\bstudent\b",
    r"\bstarter\b",
]

# Experience Disqualifiers: Any role requiring 6+ years is immediately dropped
EXPERIENCE_DISQUALIFIER_PATTERNS = [
    r"\b([6-9]|\d{2})\+?\s*(?:to\s*\d+\s*)?years?(?:\s*of)?\s*(?:relevant|experience|professional)?\b",
    r"\bminimum\s*(?:of\s*)?([6-9]|\d{2})\s*years\b",
    r"\bat least\s*([6-9]|\d{2})\s*years\b",
    r"\b([6-9]|\d{2})\s*-\s*\d+\s*years\b",
]

# Rigid Degree Disqualifiers: Block roles with strict non-communications / overly rigid degree mandates
# (Musa holds a Bachelor's in Strategic Communications)
RIGID_DEGREE_DISQUALIFIERS = [
    r"\bca\(sa\)\s*(?:is\s*)?required\b",
    r"\bcfa\s*(?:is\s*)?required\b",
    r"\bactuarial\b.*(?:degree|qualification|fellowship)\b",
    r"\bmba\s*(?:is\s*)?required\b",
    r"\bmaster'?s\s*degree\s*required\b",
    r"\bphd\s*(?:is\s*)?required\b",
    r"\bmust have a (?:degree|bachelor'?s) in computer science\b",
    r"\bdegree in computer science is (?:strictly\s*)?mandatory\b",
    r"\bbsc in engineering (?:is\s*)?required\b",
]

# South Africa Location Keywords
SA_LOCATION_KEYWORDS = [
    "south africa",
    "south-africa",
    "za",
    "cape town",
    "johannesburg",
    "joburg",
    "durban",
    "pretoria",
    "stellenbosch",
    "sandton",
    "rosebank",
    "centurion",
    "gauteng",
    "western cape",
    "remote - south africa",
    "remote, south africa",
]

# True Global / Worldwide Remote Keywords
# Standalone "remote" is NOT allowed because it often means "Remote, US only" or "Remote, India"
TRUE_GLOBAL_REMOTE_KEYWORDS = [
    "worldwide",
    "anywhere in the world",
    "global remote",
    "remote - worldwide",
    "remote (worldwide)",
    "remote - global",
    "remote (global)",
    "remote - emea",
    "remote (emea)",
    "remote - africa",
    "remote (africa)",
    "work from anywhere",
]

# Foreign Location Disqualifiers: Any role restricted to a specific foreign country or region is dropped
FOREIGN_LOCATION_DISQUALIFIERS = [
    "india",
    "united states",
    "usa",
    "u.s.",
    "us only",
    "us remote",
    "united kingdom",
    "uk only",
    "uk remote",
    "great britain",
    "london",
    "canada",
    "germany",
    "berlin",
    "france",
    "paris",
    "australia",
    "sydney",
    "singapore",
    "brazil",
    "philippines",
    "poland",
    "spain",
    "madrid",
    "netherlands",
    "amsterdam",
    "ireland",
    "dublin",
    "sweden",
    "stockholm",
    "switzerland",
    "zurich",
    "geneva",
    "japan",
    "tokyo",
    "china",
    "mexico",
    "colombia",
    "argentina",
    "chile",
    "portugal",
    "lisbon",
    "italy",
    "rome",
    "milan",
    "nigeria",
    "kenya",
    "ghana",
    "egypt",
    "apac",
    "latam",
    "latin america",
    "north america",
    "americas only",
    "us/canada",
    "eastern europe",
    "central europe",
]

# Strict Anti-Agency Keywords (If found in company description or role, discard)
AGENCY_DISQUALIFIERS = [
    "marketing agency",
    "digital marketing agency",
    "creative agency",
    "performance marketing agency",
    "advertising agency",
    "media agency",
    "digital agency",
    "client services agency",
    "client-servicing agency",
    "staff augmentation",
    "recruitment agency",
    "talent agency",
    "dev shop",
    "software house",
    "bpo",
    "call center",
    "consulting agency",
]

# Non-Permanent / Contract Disqualifiers (Especially for US/UK/EU remote)
CONTRACT_DISQUALIFIERS = [
    "contract",
    "contractor",
    "freelance",
    "freelancer",
    "part-time",
    "part time",
    "temporary",
    "temp",
    "fixed term",
    "fixed-term",
    "b2b contractor",
    "independent contractor",
    "1099",
    "hourly rate",
]

# Strict Anti-Sales Disqualifiers (Zero Sales Tolerance)
SALES_DISQUALIFIERS = [
    r"\bsales\b",
    r"\bsdr\b",
    r"\bbdr\b",
    r"\baccount executive\b",
    r"\bbusiness development representative\b",
    r"\bbusiness development executive\b",
    r"\binside sales\b",
    r"\bfield sales\b",
    r"\boutbound sales\b",
    r"\binbound sales\b",
    r"\btelemarketing\b",
    r"\btelesales\b",
    r"\bcold call",
    r"\blead generation specialist\b",
    r"\bappointment setter\b",
    r"\bclosing deals\b",
    r"\bsales representative\b",
    r"\bsales consultant\b",
    r"\bsales manager\b",
    r"\bsales director\b",
    r"\bcommercial sales\b",
    r"\bquota-carrying\b",
    r"\bcommission-based\b",
    r"\bcommission only\b",
]

# Permanent / Full-time Positive Indicators
PERMANENT_INDICATORS = [
    "full-time",
    "full time",
    "permanent",
    "indefinite",
    "indefinite contract",
    "direct hire",
    "eor",
    "employer of record",
]

# --- TARGET COMPANY ATS BOARDS & RADAR ---
# Broad cross-industry coverage: Banking, Retail/FMCG, Telecoms, Logistics, Media, and Scaleups
TARGET_BOARDS = {
    "greenhouse": [
        # Retail, E-Commerce, Logistics & Consumer
        "takealot",
        "sweepsouth",
        "superbalist",
        
        # Financial Services, Banking, Payments & Insurtech
        "yoco",
        "luno",
        "stitch",
        "peachpayments",
        "rootplatform",
        "jumo",
        "mukuru",
        "offerzen",
        "tyme",
        "discovery",
        
        # Global Cross-Industry & Technology Leaders (hiring permanent in SA / EMEA)
        "canonical",
        "gitlab",
        "automattic",
        "elastic",
        "godaddy",
        "remotecom",
        "deel",
        "oysterhr",
        "omnipresent",
        "gitkraken",
    ],
    "lever": [
        # Cross-industry & Global permanent employers
        "kraken",
        "spotify",
        "duckduckgo",
        "buffer",
        "toptal",
    ],
    "ashby": [
        # Modern product, analytics and operations teams
        "linear",
        "ramp",
        "posthog",
        "resend",
        "retool",
    ],
}

# Cross-Industry Enterprise Job Aggregators (Banking, Retail, Telecom, Manufacturing, Consumer)
ENTERPRISE_RADAR_KEYWORDS = [
    # Top South African Employers across Banking, Retail, Telecom, and FMCG
    "nedbank",
    "standard bank",
    "firstrand",
    "fnb",
    "absa",
    "capitec",
    "investec",
    "discovery",
    "sanlam",
    "old mutual",
    "shoprite",
    "checkers",
    "sixty60",
    "woolworths",
    "mr price",
    "massmart",
    "pepkor",
    "clicks",
    "dis-chem",
    "vodacom",
    "mtn",
    "multichoice",
    "naspers",
    "sasol",
    "dhl",
]

# Public Remote Feeds with zero auth needed
REMOTE_FEEDS = [
    {
        "name": "Arbeitnow",
        "url": "https://www.arbeitnow.com/api/job-board-api",
        "type": "arbeitnow_json"
    },
    {
        "name": "RemoteOK",
        "url": "https://remoteok.com/api",
        "type": "remoteok_json"
    },
    {
        "name": "Himalayas",
        "url": "https://himalayas.app/jobs/api",
        "type": "himalayas_json"
    }
]
