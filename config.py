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
# Comprehensive coverage across all 6 of Musa's career pillars:
# 1. Strategy, Operations & Business Analysis
# 2. Analytics, Data, Insights & Market Research
# 3. In-House Marketing, Growth, Brand, CRM & Lifecycle (Strictly Non-Agency)
# 4. Strategic Communications, Corporate Affairs, PR & Content Strategy
# 5. Customer Experience (CX), Customer Journey, Client Success & Delivery
# 6. Product Management & Product Operations
TARGET_ROLE_PATTERNS = [
    # 1. Strategy, Operations & Business Analysis Track
    r"\bstrategy\b.*\banalyst\b",
    r"\bstrategy\b.*\bmanager\b",
    r"\bstrategy\b.*\bspecialist\b",
    r"\bbusiness strategy\b",
    r"\bcommercial strategy\b",
    r"\bcorporate strategy\b",
    r"\brevenue strategy\b",
    r"\bstrategy and operations\b",
    r"\bstrategy & operations\b",
    r"\bstrategic initiatives\b",
    r"\bbizops\b",
    r"\bbusiness operations\b",
    r"\boperations manager\b",
    r"\boperations analyst\b",
    r"\boperations specialist\b",
    r"\boperations coordinator\b",
    r"\boperations associate\b",
    r"\boperations lead\b",
    r"\boperations delivery\b",
    r"\brevenue operations\b",
    r"\brevops\b",
    r"\bmarketing operations\b",
    r"\bcustomer operations\b",
    r"\bpartner operations\b",
    r"\bplatform operations\b",
    r"\bcontent operations\b",
    r"\bcampaign operations\b",
    r"\bbusiness process\b",
    r"\bprocess analyst\b",
    r"\bprocess specialist\b",

    # 2. Analytics, Insights, Market Research & Business Analysis Track
    r"\bbusiness analyst\b",
    r"\bdata analyst\b",
    r"\bdigital analytics\b",
    r"\banalytics specialist\b",
    r"\banalytics manager\b",
    r"\binsights analyst\b",
    r"\bcustomer insights\b",
    r"\bconsumer insights\b",
    r"\bbi analyst\b",
    r"\bbusiness intelligence analyst\b",
    r"\bperformance analyst\b",
    r"\bcommercial analyst\b",
    r"\breporting analyst\b",
    r"\bmarketing analyst\b",
    r"\bmarket research\b",
    r"\bresearch analyst\b",
    r"\bpricing analyst\b",

    # 3. In-House Marketing, Growth, Brand, CRM & Lifecycle Track (Anti-Agency shield active)
    r"\bgrowth strategist\b",
    r"\bgrowth analyst\b",
    r"\bgrowth manager\b",
    r"\bgrowth marketer\b",
    r"\bgrowth marketing\b",
    r"\bgrowth specialist\b",
    r"\bproduct marketing\b",
    r"\bmarketing manager\b",
    r"\bmarketing specialist\b",
    r"\bdigital marketing\b",
    r"\bperformance marketing\b",
    r"\bbrand manager\b",
    r"\bbrand strategist\b",
    r"\bbrand specialist\b",
    r"\bcampaign manager\b",
    r"\bcampaign specialist\b",
    r"\bin-house campaign\b",
    r"\bcrm manager\b",
    r"\bcrm specialist\b",
    r"\bcrm content\b",
    r"\blifecycle marketing\b",
    r"\bretention manager\b",
    r"\bretention specialist\b",
    r"\buser engagement\b",
    r"\bengagement manager\b",
    r"\bmarketing automation\b",
    r"\bmedia manager\b",

    # 4. Strategic Communications, PR & Content Track
    r"\bcommunications? manager\b",
    r"\bcommunications? specialist\b",
    r"\bcommunications? strategist\b",
    r"\bcommunications? officer\b",
    r"\bcommunications? coordinator\b",
    r"\bcorporate communications\b",
    r"\binternal communications\b",
    r"\bexternal communications\b",
    r"\bstrategic communications\b",
    r"\bpublic relations\b",
    r"\bpr manager\b",
    r"\bpr specialist\b",
    r"\bcontent strategist\b",
    r"\bcontent manager\b",
    r"\bsocial media manager\b",
    r"\bsocial media.*specialist\b",
    r"\bcommunity manager\b",

    # 5. Customer Experience (CX), Customer Journey, Client Success & Delivery Track
    r"\bcustomer journey\b",
    r"\bcustomer experience\b",
    r"\bcx analyst\b",
    r"\bcx manager\b",
    r"\bcx specialist\b",
    r"\bcustomer success manager\b",
    r"\bcustomer success specialist\b",
    r"\bclient success manager\b",
    r"\bclient engagement\b",
    r"\bclient solutions manager\b",
    r"\bconversion rate optimization\b",
    r"\bcro specialist\b",
    r"\bdigital experience\b",
    r"\bonboarding specialist\b",
    r"\bimplementation specialist\b",
    r"\bimplementation manager\b",
    r"\bproject coordinator\b",
    r"\bproject manager\b",
    r"\bprogram manager\b",
    r"\bprogramme manager\b",
    r"\bpmo analyst\b",
    r"\bdelivery manager\b",

    # 6. Product Track (Mid-Level)
    r"\bproduct manager\b",
    r"\bgrowth product manager\b",
    r"\bproduct owner\b",
    r"\bproduct analyst\b",
    r"\bproduct operations\b",
    r"\bproduct ops\b",
    r"\bproduct specialist\b",
    r"\bassociate product manager\b",
]

# Qualification & Degree Keywords (Musa's Academic & Core Credential Keywords)
# Allows jobs with unconventional/bespoke titles to match if the description explicitly seeks Musa's qualification
QUALIFICATION_KEYWORDS = [
    r"\bstrategic communications?\b",
    r"\bcommunication(?:s)?\s+(?:degree|qualification|diploma|science|studies|management)\b",
    r"\bmarketing\s+(?:degree|qualification|diploma|studies|management)\b",
    r"\bbcom\s+(?:in\s+)?marketing\b",
    r"\bdegree in\s+(?:[a-z]+,\s*)*(?:communications?|marketing|media|public relations|brand|journalism|business|commerce)\b",
    r"\bbachelor'?s?\s+(?:degree\s+)?in\s+(?:[a-z]+,\s*)*(?:communications?|marketing|media|public relations|brand|business|commerce)\b",
    r"\bdip(?:loma)?\s+in\s+(?:communications?|marketing|media|public relations|brand)\b",
    r"\bba\s+in\s+(?:communications?|strategic communications?|media|marketing|public relations)\b",
    r"\bmedia studies\b",
    r"\bcorporate communications?\b",
    r"\bpublic relations\s+(?:degree|qualification|diploma)\b",
]

# Valid professional role nouns for qualification/skill-rescued titles (prevents matching developers, drivers, nurses, etc.)
PROFESSIONAL_ROLE_NOUNS = [
    r"\bspecialist\b",
    r"\banalyst\b",
    r"\bmanager\b",
    r"\bcoordinator\b",
    r"\bstrategist\b",
    r"\bconsultant\b",
    r"\bofficer\b",
    r"\bowner\b",
    r"\badvisor\b",
    r"\blead\b",
    r"\bassociate\b",
    r"\bexecutive\b",
    r"\bpartner\b",
]

# Roles that are too senior/executive, purely engineering/accounting, OR starter/junior (Strictly Disqualified)
DISQUALIFIED_ROLE_PATTERNS = [
    # Senior / Executive / Leadership
    r"\bvp\b",
    r"\bvice president\b",
    r"\bdirector\b",
    r"\bhead of\b",
    r"\bhead\s*:",
    r"\bsenior manager\b",
    r"\bchief\b",
    r"\bprincipal\b",
    r"\barchitect\b",
    r"\blead\b.*\bengineer\b",
    r"\bdata engineer\b",
    r"\bsoftware engineer\b",
    r"\bengineer\b",
    r"\bengineering\b",
    r"\btechnical\b",
    r"\bsystems analyst\b",
    r"\bbusiness systems\b",
    r"\bsap\b",
    r"\berp\b",
    r"\bdeveloper\b",
    r"\bprogrammer\b",
    r"\bdevops\b",
    r"\bcybersecurity\b",
    r"\blegal\b",
    r"\battorney\b",
    r"\bcounsel\b",
    r"\bnurse\b",
    r"\bpharmacist\b",
    r"\bmedical\b",
    r"\bclinical\b",
    r"\btechnician\b",
    r"\bartisan\b",
    r"\bdriver\b",
    r"\bhuman resources\b",
    r"\bhr manager\b",
    r"\bhr\b",
    r"\breward\b",
    r"\bworkforce manager\b",
    r"\bdivisional manager\b",
    r"\bbusiness development\b",
    r"\bpayroll\b",
    r"\baccountant\b",
    r"\baccounting\b",
    r"\bbookkeeper\b",

    # Non-target specialist tracks that sometimes share "analyst" or "operations"
    r"\boperations finance\b",
    r"\bfinancial analyst\b",
    r"\btax\b",
    r"\baudit\b",
    r"\bactuarial\b",
    r"\bmanufacturing analyst\b",
    r"\bmanufacturing\b",
    r"\bmechanical\b",
    r"\bmining\b",
    r"\bfactory\b",
    r"\bprocessing plant\b",
    r"\bglazing\b",
    r"\bdealer development\b",
    r"\bsupply chain\b",
    r"\bwarehouse\b",
    r"\blogistics\b",
    r"\bfranchise manager\b",
    r"\bsecurity operations\b",

    # Foreign language-restricted or non-SA regional titles
    r"\bdutch\b",
    r"\bgerman\b",
    r"\bfrench\b",
    r"\bspanish\b",
    r"\bitalian\b",
    r"\bportuguese\b",
    r"\bmandarin\b",
    r"\barabic\b",
    r"\bcentral africa\b",
    r"\beast africa\b",
    r"\bwest africa\b",
    r"\bdach\b",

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

# Experience Disqualifiers: Any role requiring a MINIMUM of 6+ years of EXPERIENCE is dropped.
# Ranges starting at 1-5 years (e.g. "3-6 years", "4-7 years", "5-10 years") are ALLOWED by matcher.py
# because the minimum requirement is <= 5 years.
EXPERIENCE_DISQUALIFIER_PATTERNS = [
    r"\b(?:[6-9]|1[0-9]|20)\+?\s*(?:to\s*\d+\s*|[-\u2013\u2014]\s*\d+\s*)?years?['\u2019]?\s+(?:of\s+)?(?:[a-z/&-]+\s+){0,5}experience\b",
    r"\b(?:minimum|at\s+least|essential|required|experience(?:\s+level|\s+required)?)\s*[:\-\u2013\u2014]?\s*(?:of\s+|minimum\s+)?(?:[6-9]|1[0-9]|20)\+?\s*(?:to\s*\d+\s*|[-\u2013\u2014]\s*\d+\s*)?years?\b",
]

# Rigid & Technical Qualification Disqualifiers:
# Strictly blocks roles requiring Software Engineering, Computer Science, IT/Informatics,
# Engineering (BEng/BSc Eng), Quantitative/STEM, Accounting (CA(SA)/CFA/CIMA), or Legal degrees.
# (Musa holds a Bachelor's in Strategic Communications)
RIGID_DEGREE_DISQUALIFIERS = [
    # 1. Computer Science, Software Engineering & IT Degrees
    r"\bcomputer science\b",
    r"\bsoftware engineering\b",
    r"\bcomputer engineering\b",
    r"\b(?:bsc|degree|bachelor'?s?|diploma|btech|qualification)\s+(?:degree\s+)?in\s+(?:[a-z/,\s]+?\s+)?(?:it|information technology|information systems|informatics|data science)\b",
    r"\bbcom\s+(?:in\s+)?informatics\b",
    r"\bbsc\s+(?:in\s+)?(?:it|information technology|computer)\b",

    # 2. Engineering, Quantitative & Hard STEM Degrees
    r"\bb\.?eng\b",
    r"\bbsc\s*\(?eng(?:ineering)?\)?\b",
    r"\bbtech\s+engineering\b",
    r"\b(?:industrial|mechanical|electrical|electronic|chemical|civil|mechatronic|aeronautical|metallurgical)\s+engineering\b",
    r"\b(?:degree|bachelor'?s?|bsc|qualification|diploma)\s+(?:degree\s+)?in\s+(?:[a-z/,\s]+?\s+)?(?:engineering|mathematics|statistics|physics|actuarial|econometrics|quantitative)\b",
    r"\bstem\s+(?:degree|qualification|graduate)\b",

    # 3. Rigid Finance, Accounting, Legal & Postgraduate Mandates
    r"\bca\s*\(sa\)",
    r"\bcfa\b",
    r"\bcima\b",
    r"\bactuarial\b",
    r"\bllb\b",
    r"\bb\.?acc\b",
    r"\bbcom\s+(?:in\s+)?(?:accounting|financial accounting|law)\b",
    r"\bmba\s*(?:is\s*)?(?:required|mandatory|essential)\b",
    r"\bmaster'?s?\s*degree\s*(?:is\s*)?(?:required|mandatory|essential)\b",
    r"\bphd\s*(?:is\s*)?(?:required|mandatory|essential)\b",
]

# Gauteng / Johannesburg & Remote South Africa Location Keywords
SA_LOCATION_KEYWORDS = [
    "johannesburg",
    "joburg",
    "jhb",
    "gauteng",
    "sandton",
    "rosebank",
    "midrand",
    "bryanston",
    "randburg",
    "fourways",
    "woodmead",
    "melrose",
    "hyde park",
    "parktown",
    "braamfontein",
    "illovo",
    "rivonia",
    "sunninghill",
    "bedfordview",
    "edenvale",
    "kempton park",
    "isando",
    "germiston",
    "alberton",
    "roodepoort",
    "boksburg",
    "benoni",
    "centurion",
    "pretoria",
    "menlyn",
    "tshwane",
    "waterfall",
    "remote - south africa",
    "remote, south africa",
    "remote (south africa)",
    "south africa (remote)",
    "work from home",
]

# Non-Gauteng South African Cities & Provinces (Disqualified unless role also includes Gauteng/JHB or Remote)
NON_GAUTENG_SA_DISQUALIFIERS = [
    "cape town",
    "western cape",
    "stellenbosch",
    "bellville",
    "pinelands",
    "tygervalley",
    "somerset west",
    "paarl",
    "george",
    "woodstock",
    "century city",
    "maitland",
    "parow",
    "durbanville",
    "durban",
    "kwazulu-natal",
    "kzn",
    "umhlanga",
    "pietermaritzburg",
    "briardene",
    "port elizabeth",
    "gqeberha",
    "east london",
    "eastern cape",
    "bloemfontein",
    "free state",
    "polokwane",
    "limpopo",
    "nelspruit",
    "mbombela",
    "mpumalanga",
    "rustenburg",
    "north west",
    "north-west",
    "kimberley",
    "northern cape",
]

# True Global / Worldwide Remote Keywords
# Standalone "remote" is NOT allowed because it often means "Remote, US only" or "Remote, India"
TRUE_GLOBAL_REMOTE_KEYWORDS = [
    "worldwide",
    "anywhere in the world",
    "remote (anywhere)",
    "home based - worldwide",
    "home based - emea",
    "global remote",
    "remote - worldwide",
    "remote (worldwide)",
    "remote, worldwide",
    "remote - global",
    "remote (global)",
    "remote, global",
    "remote - emea",
    "remote (emea)",
    "remote, emea",
    "(emea,",
    "emea,",
    "remote - africa",
    "remote (africa)",
    "remote, africa",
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
    "central africa",
    "east africa",
    "west africa",
    "apac",
    "latam",
    "latin america",
    "north america",
    "americas only",
    "us/canada",
    "eastern europe",
    "central europe",
]

# Hidden Foreign Location Locks Inside Job Descriptions:
# Catches jobs whose header claims "Remote" or "Worldwide", but when you read the description
# it says "Remote - US", "Must reside in the United States", "US work authorization", etc.
DESCRIPTION_FOREIGN_LOCK_PATTERNS = [
    r"\bremote\s*[-–,:]\s*(?:us|usa|u\.s\.|united states|uk|united kingdom|canada|india|australia|germany|france)\b",
    r"\b(?:us|usa|u\.s\.|united states|uk|united kingdom|canada|india)\s*[-–,:]\s*remote\b",
    r"\bremote\s*\(\s*(?:us|usa|u\.s\.|united states|uk|united kingdom|canada|india)(?:\s+only)?\s*\)",
    r"\bremote\s+within\s+(?:the\s+)?(?:us|usa|u\.s\.|united states|canada|uk|united kingdom|eu|europe)\b",
    r"\bremotely\s+(?:from\s+)?(?:anywhere\s+)?(?:in|within)\s+(?:the\s+)?(?:us|usa|u\.s\.|united states|canada|uk|united kingdom)\b",
    r"\b(?:must|required to)\s+(?:be\s+)?(?:located|based|reside|living|residing)\s+in\s+(?:the\s+)?(?:us|usa|u\.s\.|united states|uk|united kingdom|canada|india|australia)\b",
    r"\b(?:authorized|eligible|legally\s+authorized)\s+to\s+work\s+in\s+(?:the\s+)?(?:us|usa|u\.s\.|united states|uk|united kingdom|canada)\b",
    r"\b(?:us|u\.s\.|united states|uk|canadian)\s+(?:work\s+authorization|citizenship|residents?\s+only|based\s+only)\b",
    r"\bposition\s+is\s+(?:only\s+)?open\s+to\s+residents\s+of\s+(?:the\s+)?(?:us|usa|united states|uk|united kingdom|canada)\b",
    r"\bwhere\s+[a-z0-9_]+\s+is\s+a\s+registered\s+employer\s+in\s+the\s+(?:us|united states|uk)\b",
]

# Strict Anti-Agency Keywords (If found in company name or description intro, discard)
AGENCY_DISQUALIFIERS = [
    "marketing agency",
    "digital marketing agency",
    "creative agency",
    "performance marketing agency",
    "advertising agency",
    "media agency",
    "digital agency",
    "pr agency",
    "communications agency",
    "client services agency",
    "client-servicing agency",
    "staff augmentation",
    "recruitment agency",
    "recruiting agency",
    "staffing agency",
    "talent agency",
    "resourcing",
    "search group",
    "personnel",
    "placements",
    "dev shop",
    "software house",
    "bpo",
    "call center",
    "call centre",
    "consulting agency",
    "talentpop",
    "hirexe",
    "jobgether",
    "simera",
    "our client",
    "our client's",
    "behalf of our client",
    "network it",
    "network recruitment",
    "network finance",
    "network contracting",
    "datafin",
    "outsized",
    "communicate recruitment",
    "e-merge",
    "parvana",
    "goldman tech",
    "adcorp",
    "manpower",
    "michael page",
    "robert walters",
    "affirmative portfolios",
    "unique personnel",
    "dante personnel",
    "dearx services",
    "tower group",
    "recruit",
    "cruit",
    "hire resolve",
    "job crystal",
    "weplace",
    "wexford",
    "sought out talent",
    "career minded",
    "werfnet",
    "goldenrule",
    "search & selection",
    "search and selection",
    "staffing",
    "talent",
    "paracon",
    "foundever",
]

# Non-Permanent / Contract Disqualifiers
# Uses specific employment phrases so words like "templates" or "vendor contracts" never false-trigger
CONTRACT_DISQUALIFIERS = [
    "independent contractor",
    "b2b contractor",
    "freelance",
    "freelancer",
    "part-time",
    "part time",
    "temporary role",
    "temporary position",
    "fixed-term contract",
    "fixed term contract",
    "6-month contract",
    "12-month contract",
    "contract role",
    "contract position",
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
        # Verified active Greenhouse endpoints with SA / EMEA / Worldwide hiring
        "canonical",
        "gitlab",
        "elastic",
        "godaddy",
        "remotecom",
        "luno",
        "offerzen",
        "binance",
        "wikimedia",
    ],
    "lever": [
        # Verified active Lever endpoints
        "spotify",
        "kraken",
        "toptal",
    ],
    "ashby": [
        # Modern product, analytics & operations teams
        "linear",
        "ramp",
        "posthog",
        "supabase",
        "buffer",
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
