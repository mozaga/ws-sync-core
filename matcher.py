"""
High-Precision Scoring & Matching Engine.
Evaluates feed items against target criteria and relevance clusters.
"""

import re
import time
from datetime import datetime
from config import (
    TARGET_ROLE_PATTERNS,
    EXPLICIT_DEGREE_QUALIFICATION_KEYWORDS,
    QUALIFICATION_KEYWORDS,
    QUALIFICATION_TITLE_ANCHORS,
    PROFESSIONAL_ROLE_NOUNS,
    DISQUALIFIED_ROLE_PATTERNS,
    EXPERIENCE_DISQUALIFIER_PATTERNS,
    RIGID_DEGREE_DISQUALIFIERS,
    CERTIFICATION_DISQUALIFIERS,
    SA_LOCATION_KEYWORDS,
    NON_GAUTENG_SA_DISQUALIFIERS,
    TRUE_GLOBAL_REMOTE_KEYWORDS,
    FOREIGN_LOCATION_DISQUALIFIERS,
    DESCRIPTION_FOREIGN_LOCK_PATTERNS,
    AGENCY_DISQUALIFIERS,
    CONTRACT_DISQUALIFIERS,
    SALES_DISQUALIFIERS,
    PERMANENT_INDICATORS,
    ENTERPRISE_RADAR_KEYWORDS
)

# Core strength clusters
SKILL_CLUSTERS = {
    "data_analytics": {
        "keywords": ["sql", "power bi", "excel", "analytics", "dashboard", "data analysis", "reporting", "google analytics", "bi"],
        "label": "Data-driven Decision Making & Analytics (Power BI / SQL / Dashboards)"
    },
    "growth_experimentation": {
        "keywords": ["a/b test", "ab test", "funnel", "conversion", "customer journey", "growth", "kpi", "acquisition", "retention"],
        "label": "Funnel Optimization & A/B Experimentation"
    },
    "cross_functional_execution": {
        "keywords": ["cross-functional", "stakeholder", "roadmap", "scrum", "agile", "jira", "asana", "notion", "miro", "figma"],
        "label": "Cross-Functional Leadership & Project Management"
    },
    "market_strategy": {
        "keywords": ["market research", "competitor analysis", "strategy", "user research", "customer insights", "surveys"],
        "label": "Market Research, Customer Insights & Commercial Strategy"
    },
    "strategic_communications": {
        "keywords": ["strategic communications", "brand", "campaign", "campaigns", "content", "public relations", "media", "messaging", "storytelling"],
        "label": "Strategic Communications, Brand & Campaign Execution"
    }
}


def evaluate_job(title: str, company: str, location: str, description: str = "", published_at: float = None) -> dict:
    """
    Evaluates a candidate job posting.
    Enforces a strict 48-hour (2-day) freshness cap.
    """
    title_lower = title.strip().lower()
    comp_lower = company.strip().lower()
    loc_lower = location.strip().lower()
    desc_lower = description.strip().lower()
    combined_text = f"{title_lower} {comp_lower} {loc_lower} {desc_lower}"

    # --- 0. HARD FILTER: SMART FRESHNESS CAP ---
    # 48 hours on normal weekdays; 72 hours over weekends/Mondays to bridge the Sat/Sun pause
    is_weekend_bridge = datetime.utcnow().weekday() in (6, 0)
    max_allowed_hours = 72.0 if is_weekend_bridge else 48.0

    hours_ago = (time.time() - published_at) / 3600.0 if published_at else 0.0
    if hours_ago > max_allowed_hours:
        return {
            "is_match": False,
            "disqualify_reason": f"Disqualified: Older than {int(max_allowed_hours/24)} days ({round(hours_ago / 24.0, 1)} days old)",
            "hours_ago": hours_ago
        }

    # --- 1. HARD FILTER: SENIORITY / STARTER / NON-TARGET PROFESSION CHECK ---
    for pat in DISQUALIFIED_ROLE_PATTERNS:
        if re.search(pat, title_lower):
            return {"is_match": False, "disqualify_reason": f"Role is disqualified by seniority/starter level ({title})"}

    # --- 1A. ROLE TITLE OR QUALIFICATION-FIRST MATCH ---
    matches_target_role = any(re.search(pat, title_lower) for pat in TARGET_ROLE_PATTERNS)
    matched_by_qualification = False
    matched_qual_phrase = ""

    if not matches_target_role:
        has_prof_noun = any(re.search(pat, title_lower) for pat in PROFESSIONAL_ROLE_NOUNS)
        has_domain_anchor = any(re.search(pat, title_lower) for pat in QUALIFICATION_TITLE_ANCHORS)
        if has_prof_noun:
            # Tier 1 Qualification Rescue: If the description EXPLICITLY asks for the candidate's
            # Strategic Communications / Communications / Marketing / PR / Media / Brand degree or NQF qualification,
            # rescue ANY non-disqualified professional title (even completely bespoke corporate titles).
            for q_pat in EXPLICIT_DEGREE_QUALIFICATION_KEYWORDS:
                qm = re.search(q_pat, desc_lower)
                if qm:
                    matches_target_role = True
                    matched_by_qualification = True
                    matched_qual_phrase = qm.group(0)
                    break

            # Tier 2 Qualification Rescue: For broader discipline mentions (without the explicit word 'degree'),
            # require a domain-relevant anchor word in the title so company blurbs never false-trigger.
            if not matches_target_role and has_domain_anchor:
                for q_pat in QUALIFICATION_KEYWORDS:
                    qm = re.search(q_pat, combined_text)
                    if qm:
                        matches_target_role = True
                        matched_by_qualification = True
                        matched_qual_phrase = qm.group(0)
                        break

    if not matches_target_role:
        return {"is_match": False, "disqualify_reason": "Title and description do not match target roles or qualifications"}

    # --- 1A-OPS. HARD FILTER: GENERIC OPERATIONS QUALIFICATION GATE ---
    # Generic titles like "Operations Manager", "Operations Coordinator", "Operations Lead" are heavily
    # overloaded in South Africa (trucking, cleaning, security, hotels, warehouses, malls, churches, HR).
    # Explicitly commercial/digital/strategy ops titles pass directly; bare generic "Operations" titles
    # MUST NOT belong to physical/industrial/facility/logistics/hospitality/HR industries AND MUST show
    # positive commercial/analytics/strategy/digital/marketing/CX proof in the description.
    is_ops_title = bool(re.search(r"\boperations\b", title_lower))
    has_explicit_target_ops_scope = bool(
        re.search(
            r"\b(?:business|bizops|strategy|strategic|marketing|marops|revenue|revops|commercial|digital|e-?commerce|customer|client|product|content|campaign|brand|media|growth|partner|platform|marketplace)\s*(?:&|and)?\s*operations\b",
            title_lower,
        )
    )
    if is_ops_title and not has_explicit_target_ops_scope:
        NON_FIT_OPS_SIGNALS = [
            "transport", "transportation", "logistics", "freight", "fleet", "truck", "haulage",
            "courier", "warehouse", "forklift", "dispatch", "cold chain", "multiload", "loads",
            "cleaning", "hygiene", "pest control", "security", "psira", "guarding",
            "hotel", "lodge", "hospitality", "restaurant", "qsr", "franchise", "kitchen", "catering",
            "dispensary", "pharmacy", "clinic", "hospital", "medical aid",
            "property", "shopping centre", "shopping center", "mall", "tenants", "lease", "facilities",
            "construction", "plant", "factory", "manufacturing", "production line", "mining", "quarry",
            "machinery", "sheq", "ohs", "health and safety", "iso 9001", "customs", "clearing and forwarding",
            "import/export", "church", "pastor", "ministry", "payroll", "ccma", "bcea", "hris",
            "human resources", "retail store", "store manager", "stocktake", "commodities",
            "farming", "agriculture", "abattoir", "panel beating", "automotive workshop", "sandvik",
            "econo foods", "frozen foods", "butchery", "bakery",
        ]
        ops_comp_desc = f"{comp_lower} {desc_lower[:1500]}"
        for bad_sig in NON_FIT_OPS_SIGNALS:
            if re.search(r"\b" + re.escape(bad_sig) + r"\b", ops_comp_desc):
                return {
                    "is_match": False,
                    "disqualify_reason": f"Disqualified: Non-fit physical/industrial/facility Operations role ('{bad_sig}')",
                }

        POSITIVE_COMMERCIAL_OPS_SIGNALS = [
            "business operations", "commercial", "strategy", "analytics", "power bi", "sql",
            "google analytics", "dashboard", "kpi", "data analysis", "customer journey",
            "customer experience", "crm", "marketing", "digital", "campaigns", "communications",
            "process improvement", "process mapping", "cross-functional", "stakeholder",
            "product", "growth", "e-commerce", "ecommerce", "saas", "fintech", "funnel",
            "conversion", "insights", "market research", "revenue", "strategic communications",
        ]
        pos_hits = sum(1 for sig in POSITIVE_COMMERCIAL_OPS_SIGNALS if sig in desc_lower)
        if pos_hits < 2:
            return {
                "is_match": False,
                "disqualify_reason": "Disqualified: Generic Operations title lacks commercial/strategy/analytics/digital scope in description",
            }

    if any(starter in desc_lower[:600] for starter in ["graduate programme", "graduate program", "traineeship program", "internship program", "no experience required"]):
        return {"is_match": False, "disqualify_reason": "Disqualified: Starter / Internship / Graduate programme detected in description"}

    # --- 1B. HARD FILTER: STRICT ZERO-SALES SHIELD ---
    for sales_pat in SALES_DISQUALIFIERS:
        if re.search(sales_pat, title_lower):
            return {"is_match": False, "disqualify_reason": f"Disqualified: Sales role detected in title ('{title}')"}

    # Also check for disguised commission / quota / cold calling in job description
    if any(q in desc_lower[:800] for q in ["quota-carrying", "cold call", "telemarketing", "commission only", "commission-based"]):
        return {"is_match": False, "disqualify_reason": "Disqualified: Sales quota / commission detected in description"}

    # --- 1C. HARD FILTER: 6+ YEARS MINIMUM EXPERIENCE DISQUALIFIER ---
    # Allows ranges whose minimum bound is 1-5 years (e.g. "3-6 years", "4-7 years", "5-10 years")
    for exp_pat in EXPERIENCE_DISQUALIFIER_PATTERNS:
        for text_source in (desc_lower, title_lower):
            for match_exp in re.finditer(exp_pat, text_source):
                prefix = text_source[max(0, match_exp.start() - 12) : match_exp.start()]
                if re.search(r"\b[1-5]\s*(?:to|[-\u2013\u2014]|or)\s*$", prefix):
                    continue
                return {
                    "is_match": False,
                    "disqualify_reason": f"Disqualified: Requires 6+ years of experience ('{match_exp.group(0)}')",
                }

    # --- 1D. HARD FILTER: TECHNICAL & RIGID QUALIFICATION DISQUALIFIER ---
    # Reject roles demanding Computer Science, Software Engineering, IT/Informatics, Engineering,
    # Quantitative, or CA(SA)/CFA degrees unless Communications, Marketing, BCom, or a Business degree
    # is explicitly listed in the SAME sentence/clause as an accepted alternative degree.
    for deg_pat in RIGID_DEGREE_DISQUALIFIERS:
        for match_deg in re.finditer(deg_pat, desc_lower):
            matched_term = match_deg.group(0)
            # Restrict alternative-degree check to the same sentence/clause so words like
            # "business stakeholders" or "management team" in neighboring sentences never bypass IT degree blocks
            raw_left = desc_lower[max(0, match_deg.start() - 90) : match_deg.start()]
            raw_right = desc_lower[match_deg.end() : min(len(desc_lower), match_deg.end() + 90)]
            left_clause = re.split(r"(?:\.\s+|;\s*|\n)", raw_left)[-1]
            right_clause = re.split(r"(?:\.\s+|;\s*|\n)", raw_right)[0]
            clause = f"{left_clause} {matched_term} {right_clause}"
            is_strictly_mandatory = any(
                w in clause for w in ["mandatory", "must have a degree in computer", "must have an it", "strictly", "only"]
            )
            allows_comms_mktg_or_bcom = bool(
                re.search(
                    r"\b(?:communications?|marketing|media|brand|public relations|commerce|b\.?com|commercial|business\s+(?:administration|management|science|studies|degree)|business(?=\s*[,/]|\s+or\b)|humanities|social\s+sciences?|arts)\b",
                    clause,
                )
            )
            if is_strictly_mandatory or not allows_comms_mktg_or_bcom:
                return {
                    "is_match": False,
                    "disqualify_reason": f"Disqualified: Technical or non-fit qualification required ('{matched_term}')",
                }

    # --- 1E. HARD FILTER: UNCONDITIONAL CERTIFICATION DISQUALIFIERS (PMP, PRINCE2, SACPCMP, ECSA, etc.) ---
    for cert_pat in CERTIFICATION_DISQUALIFIERS:
        cert_m = re.search(cert_pat, combined_text)
        if cert_m:
            return {
                "is_match": False,
                "disqualify_reason": f"Disqualified: Formal project/engineering certification sought ('{cert_m.group(0)}')",
            }

    # --- 2. HARD FILTER: STRICT ANTI-AGENCY SHIELD ---
    #Broad single-word recruitment/agency terms ("talent", "recruit", "personnel", "placements", "resourcing", "staffing")
    # must ONLY be checked in the COMPANY NAME so normal in-house job descriptions saying
    # "we are looking for a talented specialist" or "our talent acquisition team will contact you" are never falsely rejected!
    COMPANY_ONLY_AGENCY_TERMS = {
        "agency",
        "talent",
        "recruit",
        "cruit",
        "personnel",
        "placements",
        "resourcing",
        "staffing",
        "outsourcing",
        "outsource",
        "consulting agency",
        "search group",
    }
    EXACT_AGENCY_COMPANIES = {"somewhere", "somewhere.com", "ourassistants"}
    if comp_lower in EXACT_AGENCY_COMPANIES:
        return {"is_match": False, "disqualify_reason": f"Disqualified: Staffing/outsourcing agency company ('{company}')"}
    for agency_term in AGENCY_DISQUALIFIERS:
        if agency_term in comp_lower or agency_term in title_lower:
            return {"is_match": False, "disqualify_reason": f"Disqualified: Agency or client-servicing company detected ('{agency_term}')"}
        if agency_term not in COMPANY_ONLY_AGENCY_TERMS and agency_term in desc_lower[:600]:
            return {"is_match": False, "disqualify_reason": f"Disqualified: Agency or client-servicing company detected ('{agency_term}')"}

    # --- 3. HARD FILTER: STRICT LOCATION RULES (GAUTENG / JOHANNESBURG OR TRUE REMOTE) ---
    has_gauteng_or_remote_sa = any(kw in loc_lower for kw in SA_LOCATION_KEYWORDS) or any(
        kw in title_lower for kw in ("johannesburg", "gauteng", "sandton", "pretoria", "centurion", "midrand")
    )
    loc_and_title_and_intro = f"{loc_lower} {title_lower} {desc_lower[:350]}"
    has_non_gauteng_sa = any(
        re.search(r"\b" + re.escape(kw) + r"\b", loc_and_title_and_intro) for kw in NON_GAUTENG_SA_DISQUALIFIERS
    )
    is_remote_anywhere_in_sa = ("remote" in loc_lower or "work from home" in loc_lower or "home based" in loc_lower or "home-based" in loc_lower) and (
        "south africa" in loc_lower or has_gauteng_or_remote_sa
    ) and not any(re.search(r"\b" + re.escape(kw) + r"\b", f"{loc_lower} {title_lower}") for kw in NON_GAUTENG_SA_DISQUALIFIERS)

    # Disqualify non-Gauteng SA locations (e.g. Cape Town, George, Tyger Valley, Durban, Western Cape)
    if has_non_gauteng_sa and not has_gauteng_or_remote_sa:
        return {
            "is_match": False,
            "disqualify_reason": f"Disqualified: Outside Gauteng/Johannesburg ('{location}')",
        }

    # Allow bare 'South Africa' only if neither location nor description locks it to a non-Gauteng city
    is_bare_sa = loc_lower in ("south africa", "south africa, south africa", "za", "none, south africa") and not any(
        kw in desc_lower[:400] for kw in NON_GAUTENG_SA_DISQUALIFIERS
    )
    is_sa_local = has_gauteng_or_remote_sa or is_remote_anywhere_in_sa or is_bare_sa

    # Check if explicitly open to Worldwide / Global / EMEA / Africa
    # Prevent scoped country phrases like "Anywhere in France" or "EMEA - Germany" from counting as global
    has_scoped_foreign_lock = bool(
        re.search(
            r"\b(?:anywhere in|emea\s*-\s*|remote in)\s+(?:france|germany|uk|united kingdom|usa|united states|canada|spain|italy|poland|india|australia|brazil|netherlands)\b",
            loc_lower,
        )
    )
    is_true_global = (not has_scoped_foreign_lock) and any(kw in loc_lower for kw in TRUE_GLOBAL_REMOTE_KEYWORDS)

    # Immediately disqualify any role tied ONLY to specific foreign countries (without SA, EMEA, Africa, or Worldwide inclusion)
    has_foreign_restriction = False
    for f_country in FOREIGN_LOCATION_DISQUALIFIERS:
        if re.search(r'\b' + re.escape(f_country) + r'\b', loc_lower):
            has_foreign_restriction = True
            break

    if has_foreign_restriction and not is_sa_local and not is_true_global:
        return {"is_match": False, "disqualify_reason": f"Disqualified: Country-restricted location ('{location}')"}

    if not is_sa_local and not is_true_global:
        return {"is_match": False, "disqualify_reason": f"Disqualified: Location is not in South Africa or true worldwide remote ('{location}')"}

    # --- 3B. HARD FILTER: DEEP DESCRIPTION SCAN FOR HIDDEN 'REMOTE - US' / FOREIGN LOCKS ---
    # Many remote boards label a job 'Worldwide' or 'Remote' in the header, but inside the description
    # it says 'Remote - US', 'Must reside in the United States', or 'Eligible to work in the US'.
    if not is_sa_local and desc_lower:
        explicitly_welcomes_sa_or_emea = bool(
            re.search(r"\b(?:south africa|emea|africa)\b", desc_lower) or re.search(r"\b(?:south africa|emea|africa)\b", loc_lower)
        )
        if not explicitly_welcomes_sa_or_emea:
            for lock_pat in DESCRIPTION_FOREIGN_LOCK_PATTERNS:
                lock_m = re.search(lock_pat, desc_lower)
                if lock_m:
                    return {
                        "is_match": False,
                        "disqualify_reason": f"Disqualified: Hidden foreign country restriction in description ('{lock_m.group(0)}')",
                    }

    location_type = "SA_LOCAL" if is_sa_local else "GLOBAL_PERMANENT"

    # Verify it is NOT a contract/freelance/fixed-term role
    # If the title itself explicitly declares a contract/FTC/fixed-term role, always disqualify it
    is_contract_title = bool(
        re.search(r"\b(?:contract|contractor|freelance|temp|temporary|part-time|ftc|fixed\s*term)\b", title_lower)
    )
    if is_contract_title:
        return {"is_match": False, "disqualify_reason": "Disqualified: Contract / Fixed-Term role declared in title"}

    is_contract_desc = any(kw in combined_text for kw in CONTRACT_DISQUALIFIERS)
    is_explicit_permanent = any(kw in combined_text for kw in PERMANENT_INDICATORS)

    if is_contract_desc and not is_explicit_permanent:
        return {"is_match": False, "disqualify_reason": "Disqualified: Contract / Freelance / Temporary role detected"}

    # --- 4. RESUME SCORING (0 to 100) ---
    score = 50  # Base score for passing all hard filters
    matched_strengths = []
    talking_points = []

    # Role Track Alignment Bonuses across all 6 career pillars
    if any(k in title_lower for k in ["product manager", "product analyst", "growth product", "product owner", "product operations", "product ops", "product specialist"]):
        score += 15
        talking_points.append("Direct match for your target entry/growth into Product Management & Product Operations.")
    elif any(k in title_lower for k in ["business analyst", "process analyst", "business process", "commercial analyst", "strategy", "operations", "bizops", "revops"]):
        score += 15
        talking_points.append("Aligns directly with your commercial analysis, process optimization, and strategic operations background.")
    elif any(k in title_lower for k in ["marketing", "growth", "crm", "lifecycle", "retention", "campaign", "user engagement"]):
        score += 15
        talking_points.append("Directly leverages your 3+ years in in-house digital campaigns, funnel growth, and retention analytics.")
    elif any(k in title_lower for k in ["communication", "brand", "public relations", "pr ", "content", "social media", "community"]):
        score += 15
        talking_points.append("Directly aligns with your Bachelor's degree in Strategic Communications and brand narrative experience.")
    elif any(k in title_lower for k in ["customer journey", "customer experience", "client experience", "cx", "customer success", "client success", "client engagement", "client solutions", "conversion", "value proposition", "service delivery", "implementation", "onboarding"]):
        score += 15
        talking_points.append("Directly leverages your customer journey mapping, client success, and funnel conversion optimization expertise.")
    elif any(k in title_lower for k in ["data analyst", "bi analyst", "business intelligence", "analytics", "insights", "reporting", "research"]):
        score += 15
        talking_points.append("Directly leverages your SQL, Power BI, Google Analytics, and market research skillset.")
    elif matched_by_qualification:
        score += 15
        qual_note = f" ('{matched_qual_phrase}')" if matched_qual_phrase else ""
        talking_points.append(f"🎓 Direct Qualification Match: Non-standard title explicitly seeking your credentials{qual_note}.")

    # Location bonus
    if is_sa_local:
        score += 10
        talking_points.append("Direct South Africa employer/hub (High priority callback rate).")
    elif is_true_global and is_explicit_permanent:
        score += 8
        talking_points.append("Verified global permanent remote opportunity (EOR / Direct Hire).")

    # Enterprise / Industry Leader bonus (Retail, Banking, Telecoms, FMCG)
    is_enterprise_leader = any(corp in comp_lower or corp in desc_lower[:300] for corp in ENTERPRISE_RADAR_KEYWORDS)
    if is_enterprise_leader:
        score += 5
        talking_points.append(f"Major South African corporate/retail/banking leader ({company}).")

    # Resume Skill Cluster Matching
    for cluster_key, data in SKILL_CLUSTERS.items():
        matched_kws = [kw for kw in data["keywords"] if kw in combined_text]
        if matched_kws:
            score += 6
            matched_strengths.append(data["label"])
            if cluster_key == "data_analytics":
                talking_points.append("Emphasize your 3+ years in SQL, Power BI, and Google Analytics modeling for global brands (Visa, Stripe).")
            elif cluster_key == "growth_experimentation":
                talking_points.append("Highlight your Remotual & Level 180 customer journey mapping and A/B funnel optimization.")
            elif cluster_key == "market_strategy":
                talking_points.append("Leverage your INFUSEmedia market research and data-driven client recommendations.")

    # Ultra-Fresh Recency Prioritization Bonus
    if published_at:
        if hours_ago <= 3.0:
            score += 20
            talking_points.insert(0, f"🔥 ULTRA FRESH: Published {int(hours_ago*60)} mins ago — apply immediately for first-look priority!")
        elif hours_ago <= 12.0:
            score += 12
            talking_points.insert(0, f"⚡ Very Fresh: Published {int(hours_ago)} hours ago.")
        elif hours_ago <= 24.0:
            score += 6
            talking_points.insert(0, f"🕒 Fresh: Published {int(hours_ago)} hours ago.")
        else:
            talking_points.insert(0, f"📅 Published {int(hours_ago / 24)} day(s) ago.")

    # Cap score at 99
    score = min(score, 99)

    return {
        "is_match": True,
        "disqualify_reason": "",
        "match_score": score,
        "hours_ago": hours_ago,
        "location_type": location_type,
        "matched_strengths": matched_strengths,
        "talking_points": talking_points
    }
