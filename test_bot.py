"""
Self-contained Verification Test Suite.
Validates matching filters, anti-agency heuristics, permanent contract rules, and scoring.
"""

import time
from matcher import evaluate_job
from database import init_db, record_job, is_job_seen, get_stats
from notifier import build_newsletter_content

def run_tests():
    print("=" * 60)
    print("RUNNING JOB RADAR BOT VERIFICATION TESTS")
    print("=" * 60)

    test_cases = [
        {
            "name": "Target Case 1: In-House SA Product Manager (Yoco)",
            "title": "Product Manager - Merchant Growth",
            "company": "Yoco",
            "location": "Rosebank, Johannesburg, South Africa (Hybrid)",
            "description": "We are seeking a Product Manager to drive merchant onboarding funnel optimization. Experience with SQL, A/B testing, and cross-functional teams required. Full-time permanent.",
            "published_at": time.time() - 3600, # 1 hour ago
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 2: In-House SA Strategy & Ops (Takealot)",
            "title": "Strategy & Operations Analyst",
            "company": "Takealot Group",
            "location": "Johannesburg, South Africa",
            "description": "Looking for a Strategy & Operations Analyst to analyze market trends, build Power BI dashboards, and work with executive leadership. Full time.",
            "expect_match": True,
            "min_score": 80
        },
        {
            "name": "Target Case 3: Global Remote Permanent PM (GitLab)",
            "title": "Product Manager - Analytics",
            "company": "GitLab",
            "location": "Remote (Worldwide / EMEA)",
            "description": "GitLab hires anywhere in the world as permanent employees via Employer of Record. Strong data analytics, KPIs, and customer journey mapping background.",
            "expect_match": True,
            "min_score": 80
        },
        {
            "name": "Target Case 4: Major Retail Enterprise (ShopriteX / Checkers Sixty60)",
            "title": "Product Manager - Digital Customer Journeys",
            "company": "Shoprite Group",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "ShopriteX is hiring a Product Manager to lead customer journeys on Checkers Sixty60. Requires SQL, A/B testing, and cross-functional leadership.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 5: Major Banking Enterprise (Nedbank)",
            "title": "Business Strategy Analyst",
            "company": "Nedbank",
            "location": "Sandton, Johannesburg",
            "description": "Drive commercial strategy, operations optimization, Power BI dashboards, and executive reporting. 3+ years experience. Bachelor degree. Permanent full-time.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 6: In-House Customer Journey Specialist (Woolworths)",
            "title": "Customer Journey & Digital Analytics Specialist",
            "company": "Woolworths",
            "location": "South Africa (Remote)",
            "description": "Optimize customer journey touchpoints across the Woolworths digital app and online store. Experience with Google Analytics, SQL, and A/B testing. 2-4 years experience.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 7: In-House Campaign Operations (MultiChoice)",
            "title": "Campaign Manager - In-House Operations",
            "company": "MultiChoice",
            "location": "Randburg, Johannesburg",
            "description": "Managing retention and growth email and digital campaigns for Showmax. Cross-functional team coordination, reporting and analytics.",
            "expect_match": True,
            "min_score": 80
        },
        {
            "name": "Target Case 8: In-House Communications Manager (Heineken SA)",
            "title": "Communication Manager Savanna",
            "company": "The HEINEKEN Company",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "For over 25 years our brand has led the market. Seeking 3-5 years of experience in strategic communications, brand campaigns, and reporting templates.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 9: In-House CRM & Lifecycle Marketing Manager (Old Mutual)",
            "title": "CRM & Lifecycle Marketing Manager",
            "company": "Old Mutual",
            "location": "Sandton, Johannesburg, South Africa",
            "description": "Lead customer retention, funnel conversion, and A/B testing across digital lifecycle channels. 3+ years experience.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 10: In-House Business Process Analyst (Sanlam)",
            "title": "Business Process Analyst",
            "company": "Sanlam",
            "location": "Centurion, Gauteng, South Africa",
            "description": "Analyze commercial processes, build Power BI dashboards, and support cross-functional operational transformation.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 11: In-House Customer Experience / Success Manager (LSEG)",
            "title": "Customer Success Manager - Data and Analytics",
            "company": "LSEG",
            "location": "Johannesburg, South Africa",
            "description": "Drive enterprise client adoption, data reporting, and customer journey optimization across financial data feeds.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 12: Bespoke Title Matched via Qualification Keyword (Discovery Vitality)",
            "title": "Vitality Member Value Proposition & Loyalty Specialist",
            "company": "Discovery",
            "location": "Sandton, Johannesburg, South Africa",
            "description": "Requires a Bachelor's degree in Strategic Communications, Marketing, or Media Studies. Drive member retention, Google Analytics reporting, Power BI dashboards, and A/B testing.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 13: Experience Range Starting at 5 Years ('5–10 years’ experience' -> Qualifies!)",
            "title": "Business Integration & Operations Specialist",
            "company": "Nedbank",
            "location": "Johannesburg, South Africa",
            "description": "Minimum Experience Level: 5–10 years’ experience within Business Banking operations, commercial strategy, and reporting dashboards (3 to 6 years in digital analytics).",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 14: In-House Intro Mentioning 'Talents' or 'Recruitment Process' (World Fuel / M-KOPA)",
            "title": "Senior Digital Marketing Specialist",
            "company": "World Fuel",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "We are industry leaders due to the innumerable talents of our team. Our recruitment process is fast. Seeking a talented digital marketer with a degree in Marketing or Communications, 4+ years experience in campaign operations and Google Analytics.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 15: Multi-Disciplinary BA Degree List ('BCom, Computer Science or Engineering' -> Qualifies!)",
            "title": "Business Analyst",
            "company": "Seacom Ltd",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "EDUCATION: Minimum B.Com, Business, Computer Science or Engineering Degree. 4-5 years experience in business process mapping, customer journeys, and Agile user stories.",
            "expect_match": True,
            "min_score": 80
        },
        {
            "name": "Target Case 16: PNet Gauteng Suburb Hub (Samrand / Longmeadow / Meadowdale)",
            "title": "Product Manager",
            "company": "Poynting Group",
            "location": "Samrand, South Africa",
            "description": "Own the product roadmap, customer insights, and commercial launch strategy. 3-5 years experience in product management and analytics.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 17: PNet JHB Northern Suburbs (Not Confused with Cape Town Northern Suburbs)",
            "title": "Marketing Manager",
            "company": "Apex Consumer Brands",
            "location": "JHB - Northern Suburbs, South Africa",
            "description": "Lead in-house brand strategy, digital campaigns, CRM retention, and Google Analytics reporting. 3-5 years experience.",
            "expect_match": True,
            "min_score": 85
        },
        {
            "name": "Target Case 18: Bespoke Non-Standard Title Rescued by Explicit SA Qualification (NQF 7 Strategic Comms)",
            "title": "Alumni & External Relations Coordinator",
            "company": "Standard Bank",
            "location": "Rosebank, Johannesburg, South Africa",
            "description": "Permanent full-time role driving stakeholder engagement and narrative strategy. Requires an NQF Level 7 qualification in Strategic Communications, Marketing or Public Relations. 3-5 years experience.",
            "expect_match": True,
            "min_score": 75
        },
        {
            "name": "Target Case 19: Non-Standard Title Rescued by Tertiary Marketing/Brand Qualification",
            "title": "Sponsorships & Activations Lead",
            "company": "Discovery",
            "location": "Sandton, Gauteng, South Africa",
            "description": "Lead national brand sponsorships and experiential activations. Relevant tertiary qualification in Marketing, Brand Management or Communications required. 3-5 years experience.",
            "expect_match": True,
            "min_score": 75
        },
        {
            "name": "Target Case 20: Scoped Commercial/Business Operations Role Still Qualifies",
            "title": "Business Operations Manager",
            "company": "Takealot",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "Permanent role optimizing commercial KPIs, dashboards, SQL analytics, and cross-functional stakeholder workflows. 3-5 years experience.",
            "expect_match": True,
            "min_score": 80
        },
        {
            "name": "Disqualification Case 1: Marketing Agency (Strict Exclusion)",
            "title": "Product Operations Lead",
            "company": "Vivid Media Digital Agency",
            "location": "Cape Town, South Africa",
            "description": "We are a full-service creative agency and digital marketing agency delivering client services across retail brands.",
            "expect_match": False,
            "disqualify_keyword": "agency"
        },
        {
            "name": "Disqualification Case 2: Contract / Freelance (Strict Exclusion)",
            "title": "Associate Product Manager",
            "company": "TechStream US",
            "location": "Remote (Worldwide)",
            "description": "This is a 6-month contract role for an independent contractor / freelancer with hourly billing rate.",
            "expect_match": False,
            "disqualify_keyword": "contract"
        },
        {
            "name": "Disqualification Case 3: Strict Zero-Sales (SDR / BDR)",
            "title": "Sales Development Representative",
            "company": "Enterprise Software Co",
            "location": "Johannesburg, South Africa",
            "description": "Outbound prospecting, booking meetings, and hitting sales quotas.",
            "expect_match": False,
            "disqualify_keyword": "sales"
        },
        {
            "name": "Disqualification Case 4: Strict Zero-Sales (Account Executive)",
            "title": "Commercial Account Executive - Sales",
            "company": "Cloud Retail Solutions",
            "location": "Cape Town, South Africa",
            "description": "Closing deals and managing end-to-end sales pipelines.",
            "expect_match": False,
            "disqualify_keyword": "sales"
        },
        {
            "name": "Disqualification Case 5: Executive Level (VP/Director)",
            "title": "Vice President of Product Management",
            "company": "Enterprise Tech",
            "location": "Johannesburg, South Africa",
            "description": "Seeking VP with 15+ years experience managing a department.",
            "expect_match": False,
            "disqualify_keyword": "seniority"
        },
        {
            "name": "Disqualification Case 6: Starter Role (Junior Product Manager)",
            "title": "Junior Product Manager",
            "company": "Discovery",
            "location": "Sandton, Johannesburg",
            "description": "Entry-level starter role for candidates beginning their product career.",
            "expect_match": False,
            "disqualify_keyword": "starter"
        },
        {
            "name": "Disqualification Case 7: Starter Role (Graduate Programme)",
            "title": "Graduate Business Analyst",
            "company": "Standard Bank",
            "location": "Johannesburg, South Africa",
            "description": "Join our 2026 Graduate Programme for fresh university graduates.",
            "expect_match": False,
            "disqualify_keyword": "starter"
        },
        {
            "name": "Disqualification Case 8: Starter Role (Internship)",
            "title": "Strategy & Operations Intern",
            "company": "Takealot",
            "location": "Cape Town",
            "description": "6-month internship for current students and beginners.",
            "expect_match": False,
            "disqualify_keyword": "starter"
        },
        {
            "name": "Disqualification Case 9: Excessive Experience (Requires 7+ Years)",
            "title": "Product Operations Lead",
            "company": "Discovery Health",
            "location": "Sandton, Johannesburg",
            "description": "We require a minimum of 7 years experience leading large enterprise product operations.",
            "expect_match": False,
            "disqualify_keyword": "experience"
        },
        {
            "name": "Disqualification Case 9B: Domain Words Between Years & Experience ('10 Years operations management experience')",
            "title": "Operations Manager",
            "company": "ABSA BANK LIMITED",
            "location": "Johannesburg, South Africa",
            "description": "With over 100 years of rich history. 10 Years operations management experience in financial services.",
            "expect_match": False,
            "disqualify_keyword": "experience"
        },
        {
            "name": "Disqualification Case 9C: Experience Level Before Years ('Minimum Experience Level 7 years')",
            "title": "Manager: Foreign Exchange Operations",
            "company": "Nedbank",
            "location": "Johannesburg, South Africa",
            "description": "Minimum Experience Level 7 years in financial markets and 3 years in a managerial role.",
            "expect_match": False,
            "disqualify_keyword": "experience"
        },
        {
            "name": "Disqualification Case 7: Rigid Degree (CA(SA) Required)",
            "title": "Commercial Strategy Analyst",
            "company": "Investec",
            "location": "Sandton, Johannesburg",
            "description": "Financial strategy role. CA(SA) is required. Completed articles mandatory.",
            "expect_match": False,
            "disqualify_keyword": "degree"
        },
        {
            "name": "Disqualification Case 8: Rigid Degree (Computer Science Mandatory)",
            "title": "Product Manager - Core Systems",
            "company": "Fintech Lab",
            "location": "Cape Town",
            "description": "Must have a degree in Computer Science to qualify for consideration.",
            "expect_match": False,
            "disqualify_keyword": "degree"
        },
        {
            "name": "Disqualification Case 8B: Technical Qualification (Software Engineering / IT)",
            "title": "Business Analyst - Core Systems",
            "company": "Standard Bank",
            "location": "Johannesburg, South Africa",
            "description": "Qualifications: BSc in Computer Science, Software Engineering, or Information Systems. 3 years experience in Agile.",
            "expect_match": False,
            "disqualify_keyword": "qualification"
        },
        {
            "name": "Disqualification Case 8C: Technical Qualification (Industrial / Mechanical Engineering)",
            "title": "Operations Specialist",
            "company": "Sasol",
            "location": "Sandton, Johannesburg",
            "description": "Minimum requirements: BEng or BSc in Industrial Engineering, Chemical Engineering, or Mathematics.",
            "expect_match": False,
            "disqualify_keyword": "qualification"
        },
        {
            "name": "Disqualification Case 9: Non-target engineering role",
            "title": "Senior Backend Go Engineer",
            "company": "Luno",
            "location": "Cape Town",
            "description": "Writing microservices in Go and Kubernetes.",
            "expect_match": False,
            "disqualify_keyword": "title"
        },
        {
            "name": "Disqualification Case 10: Older than 2 Days (3 days old)",
            "title": "Product Manager - Digital Banking",
            "company": "Standard Bank",
            "location": "Johannesburg, South Africa",
            "description": "Leading digital banking initiatives.",
            "published_at": time.time() - (72 * 3600), # 72 hours ago
            "expect_match": False,
            "disqualify_keyword": "days old"
        },
        {
            "name": "Disqualification Case 11: Foreign Location (India)",
            "title": "Product Manager",
            "company": "Canonical",
            "location": "Home Based - India",
            "description": "Leading open source initiatives.",
            "expect_match": False,
            "disqualify_keyword": "country-restricted"
        },
        {
            "name": "Disqualification Case 12: Foreign Location (Remote, United States)",
            "title": "Product Manager - Growth",
            "company": "GitLab",
            "location": "Remote, United States",
            "description": "Growth product management.",
            "expect_match": False,
            "disqualify_keyword": "country-restricted"
        },
        {
            "name": "Disqualification Case 13: Foreign Location (Remote, United Kingdom)",
            "title": "Strategy & Operations Analyst",
            "company": "Fintech Global",
            "location": "Remote, United Kingdom",
            "description": "Commercial strategy.",
            "expect_match": False,
            "disqualify_keyword": "country-restricted"
        },
        {
            "name": "Disqualification Case 14: Hidden 'Remote - US' inside Description (Fake Worldwide Header)",
            "title": "Product Operations Manager",
            "company": "Smartsheet",
            "location": "Remote (Anywhere in the World)",
            "description": "Headquarters: Remote - US. You may work remotely from anywhere in the US where Smartsheet is a registered employer. Must be authorized to work in the United States.",
            "expect_match": False,
            "disqualify_keyword": "hidden foreign"
        },
        {
            "name": "Disqualification Case 15: Non-Gauteng SA Location (Cape Town / Western Cape On-Site)",
            "title": "Business Process Analyst",
            "company": "PPS",
            "location": "Cape Town, Western Cape, South Africa",
            "description": "On-site role at our Cape Town office analyzing business processes.",
            "expect_match": False,
            "disqualify_keyword": "outside gauteng"
        },
        {
            "name": "Disqualification Case 16: Out-of-Orbit Role (Fund Manager / Finance)",
            "title": "Fund Manager",
            "company": "Discovery Limited",
            "location": "Sandton, Johannesburg, South Africa",
            "description": "Manage multi-asset institutional funds. Requires degree in Commerce, Excel, reporting, and stakeholder management.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 17: Out-of-Orbit Role (Regulatory Affairs Associate - Pharma/Contract)",
            "title": "Regulatory Affairs Associate (Fixed Term Contract)",
            "company": "Novartis",
            "location": "Midrand, Gauteng, South Africa",
            "description": "Full-time 12-month fixed term contract. Prepare SAHPRA dossiers. Requires BPharm or Life Sciences degree.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 18: Out-of-Orbit Role (Planning and Procurement Officer)",
            "title": "Planning and Procurement Officer",
            "company": "The Beverage Company",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "Manage supplier contracts, purchasing, Excel reporting, and stakeholder KPIs.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 19: Project Manager Role (Excluded Engineering/PM Track)",
            "title": "Commercial Project Manager",
            "company": "Innomotics",
            "location": "Midrand, Gauteng, South Africa",
            "description": "Manage commercial delivery schedules, stakeholder reporting, and cross-functional teams. 3-5 years experience.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 20: Project Coordinator Role (Excluded PM Track)",
            "title": "Project Coordinator: Strategic Projects & NIPP",
            "company": "Liebherr Africa",
            "location": "Springs, Gauteng, South Africa",
            "description": "Coordinate strategic project timelines, reporting dashboards, and stakeholder updates. 3 years experience.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 21: Formal PM Certification Sought (PMP / PRINCE2)",
            "title": "Business Transformation Specialist",
            "company": "Enterprise Corp",
            "location": "Sandton, Gauteng, South Africa",
            "description": "Lead business transformation initiatives. PMP or PRINCE2 certification in Project Management required. 3-5 years experience.",
            "expect_match": False,
            "disqualify_keyword": "certification"
        },
        {
            "name": "Disqualification Case 22: IT Role in Title (Business Analyst (IT) @ Kaelo)",
            "title": "Business Analyst (IT)",
            "company": "Kaelo",
            "location": "Sandton, Gauteng, South Africa",
            "description": "Department: IT / Business Solutions. Bridge the gap between business stakeholders and technical delivery teams.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 23: ICT / Support Desk / Cloud / Software Role",
            "title": "ICT Operations Manager",
            "company": "Enterprise Corp",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "Oversee ICT operations, network infrastructure, and stakeholder SLA reporting. 3-5 years experience.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 24: IT Degree Required (Not Bypassed by 'Business Stakeholders' in Next Sentence)",
            "title": "Operations Specialist",
            "company": "Enterprise Corp",
            "location": "Sandton, Gauteng, South Africa",
            "description": "Requires a Bachelor's degree in Information Technology or IT qualification. You will partner with business stakeholders and senior management.",
            "expect_match": False,
            "disqualify_keyword": "qualification"
        },
        {
            "name": "Disqualification Case 25: IT Certification Sought (ITIL / AWS Certified / CCNA)",
            "title": "Service Delivery Manager",
            "company": "Enterprise Corp",
            "location": "Midrand, Gauteng, South Africa",
            "description": "Manage enterprise service delivery SLAs and stakeholder reporting. ITIL v4 certification required. 3-5 years experience.",
            "expect_match": False,
            "disqualify_keyword": "certification"
        },
        {
            "name": "Disqualification Case 26: Physical / Transport Operations Manager",
            "title": "Operations Manager",
            "company": "VHAMBA TRANSPORTATION SERVICES",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "Manage daily fleet schedules, long-haul trucks, drivers, and freight dispatch across Gauteng. 3-5 years experience.",
            "expect_match": False,
            "disqualify_keyword": "operations"
        },
        {
            "name": "Disqualification Case 27: Generic Operations Manager Without Commercial/Analytics Scope",
            "title": "Senior Operations Manager",
            "company": "ARVO",
            "location": "Sandton, Gauteng, South Africa",
            "description": "Oversee daily operational procedures, rosters, and site supervision for our regional branch.",
            "expect_match": False,
            "disqualify_keyword": "operations"
        },
        {
            "name": "Disqualification Case 28: People / HR Operations Role",
            "title": "People Operations Specialist",
            "company": "InvenTel",
            "location": "Johannesburg, Gauteng, South Africa",
            "description": "Manage employee onboarding, payroll coordination, and HRIS administration. 3 years experience.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 29: Hospitality / Cleaning / Dispensary Operations Role",
            "title": "Hotel Operations Manager",
            "company": "Afrique Hospitality",
            "location": "Sandton, Gauteng, South Africa",
            "description": "Manage hotel front desk, housekeeping, and food & beverage guest operations.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        },
        {
            "name": "Disqualification Case 30: Company Named 'Agency' / 'Outsource' / Staffing Agency (Blacksmith Agency / DigiOutsource / Somewhere)",
            "title": "Performance Marketing Manager",
            "company": "Blacksmith Agency",
            "location": "Remote, South Africa",
            "description": "Full-time remote performance marketing manager managing paid media campaigns.",
            "expect_match": False,
            "disqualify_keyword": "agency"
        },
        {
            "name": "Disqualification Case 31: Staffing & Outsourcing in Role Title (OurAssistants)",
            "title": "Customer Success Manager - Staffing & Outsourcing",
            "company": "Global Client Co",
            "location": "Remote, South Africa",
            "description": "Manage client accounts for remote staffing teams.",
            "expect_match": False,
            "disqualify_keyword": "agency"
        },
        {
            "name": "Disqualification Case 32: Reception / Beauty Spa Hybrid Role",
            "title": "Reception & Digital Marketing Coordinator",
            "company": "Fairland beauty spa",
            "location": "Fairland, South Africa",
            "description": "Manage front desk reception and social media posts.",
            "expect_match": False,
            "disqualify_keyword": "disqualified"
        }
    ]

    passed = 0
    failed = 0

    for idx, tc in enumerate(test_cases, 1):
        result = evaluate_job(
            title=tc["title"],
            company=tc["company"],
            location=tc["location"],
            description=tc["description"],
            published_at=tc.get("published_at")
        )

        matched = result["is_match"]
        score = result.get("match_score", 0)

        if matched == tc["expect_match"]:
            if matched and score < tc.get("min_score", 0):
                print(f"❌ Test {idx} FAILED [{tc['name']}]: Score {score} was below minimum {tc['min_score']}")
                failed += 1
            else:
                print(f"✅ Test {idx} PASSED [{tc['name']}] (Matched: {matched}, Score: {score}%)")
                if matched:
                    print(f"   💡 Talking Points generated: {len(result.get('talking_points', []))} points")
                passed += 1
        else:
            print(f"❌ Test {idx} FAILED [{tc['name']}]: Expected match={tc['expect_match']}, got {matched}. Reason: {result.get('disqualify_reason')}")
            failed += 1

    # Test Newsletter Digest Template Generation
    print("\n" + "-" * 40)
    print("Testing Newsletter Digest Formatter Output...")
    sample_jobs = [
        {
            "title": "Product Manager - Merchant Growth",
            "company": "Yoco",
            "match_score": 93,
            "location": "Cape Town, South Africa (Remote)",
            "url": "https://boards.greenhouse.io/yoco/jobs/123456",
            "talking_points": [
                "Direct match for your target entry/growth into Product Management.",
                "Emphasize your 3+ years in SQL, Power BI, and Google Analytics modeling for global brands (Visa, Stripe).",
                "Highlight your Remotual & Level 180 customer journey mapping and A/B funnel optimization."
            ],
            "matched_strengths": ["Data-driven Decision Making", "Funnel Optimization & A/B Experimentation"]
        },
        {
            "title": "Customer Journey & Analytics Specialist",
            "company": "Woolworths",
            "match_score": 92,
            "location": "Cape Town, South Africa",
            "url": "https://careers.woolworths.co.za/jobs/987654",
            "talking_points": [
                "Directly leverages your 3+ years in analytics, customer journey mapping, and campaign optimization.",
                "Direct South Africa employer/hub (High priority callback rate)."
            ],
            "matched_strengths": ["Customer Journey Mapping", "Digital Analytics"]
        }
    ]
    subj, plain, html = build_newsletter_content(sample_jobs)
    assert "[Sync]" in subj
    assert "Ref #93" in subj
    assert "Yoco" in html
    assert "Woolworths" in html
    assert "Synced Reference Notes" in html
    assert "Automated cloud workspace sync complete" in html
    print("✅ Discreet Workspace Sync template & two-tier layout generated successfully!")

    # Verify Office Hours Blackout weekend immunity
    from run import is_office_hours_blackout
    from datetime import datetime
    import unittest.mock as mock
    
    # Simulate Sunday midday (12:00 SAST) -> Should NEVER blackout on weekend
    with mock.patch("run.datetime") as mock_dt:
        mock_dt.utcnow.return_value = datetime(2026, 11, 15, 10, 0) # Sunday 12:00 SAST
        assert is_office_hours_blackout() is False, "Sunday should NOT be blacked out"
    print("✅ Weekend blackout immunity verified (Sunday delivers freely)!")

    # Simulate Monday midday (12:00 SAST) -> Should blackout on weekday
    with mock.patch("run.datetime") as mock_dt:
        mock_dt.utcnow.return_value = datetime(2026, 11, 16, 10, 0) # Monday 12:00 SAST
        assert is_office_hours_blackout() is True, "Monday office hours should be blacked out"
    print("✅ Weekday office hours blackout verified (Monday daytime is silenced)!")

    # Verify Cross-Platform Deduplication (LinkedIn vs PNet / Indeed different URLs & company aliases like TFG / The Foschini Group)
    from database import generate_job_hash, are_same_job
    h1 = generate_job_hash("Lesaka Technologies Inc.", "Business Analyst", "https://za.linkedin.com/jobs/view/111")
    h2 = generate_job_hash("Lesaka Technologies (Pty) Ltd", "Business Analyst", "https://www.pnet.co.za/jobs--222")
    assert h1 == h2, f"Expected identical cross-platform hash, got {h1} != {h2}"
    h_tfg1 = generate_job_hash("The Foschini Group", "Brand Manager - Volpes", "https://www.pnet.co.za/1")
    h_tfg2 = generate_job_hash("TFG (The Foschini Group)", "Brand Manager - Volpes", "https://za.linkedin.com/2")
    h_tfg3 = generate_job_hash("TFG", "Brand Manager - Volpes", "https://za.indeed.com/3")
    assert h_tfg1 == h_tfg2 == h_tfg3, f"Expected TFG aliases to produce identical hash, got {h_tfg1}, {h_tfg2}, {h_tfg3}"
    # Verify spacing/suffix/alias duplicates (BET SOFTWARE vs BETSoftware, MACH10 vs MACH10 Automotive, FirstRand vs RMB, ref numbers)
    assert are_same_job("BET SOFTWARE", "Product Manager (BET)", "BETSoftware", "Product Manager (BET)")
    assert are_same_job("MACH10", "Service Operations Lead (Remote, South Africa)", "MACH10 Automotive", "Service Operations Lead")
    assert are_same_job("FirstRand", "Marketing Manager", "RMB - Rand Merchant Bank", "Marketing Manager (JHB)")
    assert are_same_job("PayInc", "Business Analyst - (847)", "PayInc", "Business Analyst")
    # Verify Path C direct corporate portal <-> job board cross-source deduplication
    assert are_same_job("FirstRand / FNB / RMB", "Manager: Brand Strategy - Sandton", "FNB South Africa", "Brand Strategy Manager")
    assert are_same_job("Standard Bank Group", "Customer Experience Manager (JHB North)", "Standard Bank", "Customer Experience Manager")
    assert are_same_job("Aspen Pharma Group", "Brand Manager – Consumer FMCG (JHB North)", "Aspen Pharma Group", "Brand Manager – Consumer FMCG")
    assert are_same_job("Nestle", "Digital Marketing Specialist - Hybrid", "Nestlé South Africa", "Specialist: Digital Marketing")
    assert are_same_job("Takealotcom", "Product Operations Manager", "Takealot.com", "Product Operations Manager (Remote - South Africa)")
    assert are_same_job("EY South Africa", "Strategy Analyst - JR10452", "Ernst & Young", "Strategy Analyst")
    assert are_same_job("AB InBev / SAB", "Trade Marketing Manager", "South African Breweries", "Trade Marketing Manager | Johannesburg")
    assert are_same_job("Pick n Pay", "Category Manager (Permanent)", "PnP", "Category Manager - Gauteng")
    assert are_same_job("Relx / LexisNexis", "Product Marketing Manager", "LexisNexis South Africa", "Product Marketing Manager")
    assert are_same_job("Lula (Lulalend)", "Growth Marketing Manager", "Lulalend", "Growth Marketing Manager")
    # Short company alias safety: 'EY' must NEVER falsely collide with 'Keycom'
    assert not are_same_job("EY", "Marketing Manager", "Keycom Holdings", "Marketing Manager")
    print("✅ Cross-platform & Path C direct-portal deduplication verified!")

    # Verify Path C direct corporate & Workday ATS parsers
    from config import TARGET_BOARDS
    from fetchers.bizcommunity import _parse_biz_time
    from fetchers.simplify_sa import _parse_simplify_date
    from fetchers.workday import parse_workday_posted_on, select_workday_batch
    from fetchers.sa_enterprises import (
        SF_RMK_PORTALS,
        ORACLE_HCM_PORTALS,
        SMARTRECRUITERS_PORTALS,
        BREEZY_PORTALS,
        RECRUITEE_PORTALS,
    )
    import time as _time

    _now = _time.time()
    biz_ts, biz_coarse = _parse_biz_time("2 days")
    assert 40 * 3600 < (_now - biz_ts) < 47 * 3600 and biz_coarse is True
    biz_hr, biz_hr_coarse = _parse_biz_time("3 hours")
    assert 2.5 * 3600 < (_now - biz_hr) < 3.5 * 3600 and biz_hr_coarse is False

    simp_hr = _parse_simplify_date("10 hours ago")
    assert 9.5 * 3600 < (_now - simp_hr) < 10.5 * 3600

    wd_today, wd_c1 = parse_workday_posted_on("Posted Today")
    assert (_now - wd_today) < 3600 and wd_c1 is True
    wd_2d, wd_c2 = parse_workday_posted_on("Posted 2 Days Ago")
    assert 40 * 3600 < (_now - wd_2d) < 47 * 3600 and wd_c2 is True
    wd_old, _ = parse_workday_posted_on("Posted 30+ Days Ago")
    assert (_now - wd_old) > 20 * 86400

    wd_portals = TARGET_BOARDS.get("workday", [])
    b0 = select_workday_batch(wd_portals, datetime(2027, 1, 2, 10, 0))
    b1 = select_workday_batch(wd_portals, datetime(2027, 1, 2, 10, 30))
    assert len(wd_portals) >= 19, f"Expected 19+ Workday portals, got {len(wd_portals)}"
    assert len({p['company'] for p in b0 + b1}) == len(wd_portals), "Hourly Workday rotation must cover 100% of portals"

    total_direct_portals = (
        len(SF_RMK_PORTALS) + len(ORACLE_HCM_PORTALS) + len(SMARTRECRUITERS_PORTALS)
        + len(BREEZY_PORTALS) + len(RECRUITEE_PORTALS) + len(wd_portals)
    )
    assert total_direct_portals >= 43, f"Expected 43+ direct SA corporate portals, got {total_direct_portals}"
    print(f"✅ Dedicated Workday ATS ({len(wd_portals)} portals) & {total_direct_portals} total direct corporate portals validated!")

    # Verify Option 1 LinkedIn Hiring Posts parser & noise shields
    from fetchers.linkedin_posts import _is_valid_hiring_post, _extract_role_title, _extract_company_or_poster, _extract_location
    good_post = "We're hiring! Discovery is hiring a Brand Strategist to join our Sandton team. Permanent full-time role."
    assert _is_valid_hiring_post(good_post) is True
    assert _extract_role_title(good_post).lower() == "brand strategist"
    assert _extract_company_or_poster(good_post) == "Discovery (LinkedIn Post)"
    assert "sandton" in _extract_location(good_post, "").lower()
    assert are_same_job("Discovery (LinkedIn Post)", "Brand Strategist", "Discovery Limited", "Brand Strategist")
    assert _is_valid_hiring_post("❌ APPLICATIONS CLOSED ❌ We're hiring a Marketing Manager in Sandton.") is False
    assert _is_valid_hiring_post("My son Jean is looking for an opportunity in Johannesburg.") is False
    assert _is_valid_hiring_post("Job Vacancies at PwC South Africa Apply Here #latestjobs #jobopportunities #myjobmagsouthafrica") is False
    print("✅ LinkedIn Hiring Posts RSS parser, noise shields & dedup validated!")

    print("\n" + "=" * 60)
    print(f"TEST RESULTS: {passed} PASSED, {failed} FAILED")
    print("=" * 60)

if __name__ == "__main__":
    run_tests()
