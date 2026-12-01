"""Dynamic mock data for the Adversarial Wargame & Competitive Intelligence UI.

Provides realistic sample Pydantic objects (CompetitorXRay, WargameTurn, Battlecard)
dynamically tailored to the target company so the Streamlit war-room UI can be tested
with zero API credits without hardcoded company assumptions.
"""

from schemas import Battlecard, CompetitorXRay, PainPoint, WargameTurn


def get_mock_xray(
    company_name: str = "Acme Corp",
    domain: str = "acme.com",
) -> CompetitorXRay:
    """Return a realistic CompetitorXRay object dynamically tailored to company_name and domain."""
    clean_name = company_name.strip() or "Target Competitor"
    clean_domain = domain.strip() or "target.com"
    is_consumer = any(k in clean_name.lower() for k in ("swiggy", "zomato", "zepto", "blinkit", "instamart"))

    if is_consumer:
        pain_points = [
            PainPoint(
                category="Surge & Hidden Delivery Fees",
                summary=f"Customers report unexpected packaging charges, rain surge fees, and platform handling fees added at checkout on {clean_name}.",
                evidence_quote=(
                    f'"Order total was ₹249, but extra delivery and platform handling fees added another ₹55 at final checkout." — Reddit discussion'
                ),
            ),
            PainPoint(
                category="Delivery Delays & Cold Deliveries",
                summary=f"Peak-hour dispatch delays and delivery routing friction impact order quality and turnaround time.",
                evidence_quote=(
                    f'"Order arrived 45 minutes late during dinner slot with cold food and zero delivery partner contact." — Trustpilot Review'
                ),
            ),
            PainPoint(
                category="Customer Support & Refund Bot Loops",
                summary=f"Automated chatbot support loops make item replacement and order refund resolution frustrating for users.",
                evidence_quote=(
                    f'"Missing item was rejected by the automated support bot. It took 3 attempts to speak with a human support agent." — MouthShut Review'
                ),
            ),
        ]
        seo_pages = [
            f"https://{clean_domain}/deals-and-offers",
            f"https://{clean_domain}/delivery-partner-onboarding",
            f"https://{clean_domain}/restaurant-partner-signup",
            f"https://{clean_domain}/faq-order-refunds",
        ]
        pricing_text = (
            f"Hyper-local delivery fee and commission model. Monetizes via platform handling fees, surge delivery pricing, "
            f"restaurant/merchant take-rates (18-28%), and paid consumer subscription memberships."
        )
        vulnerabilities = [
            f"High customer churn vulnerability to competitors offering zero-fee delivery and transparent flat pricing.",
            f"Rider fleet allocation and last-mile logistics friction causing margin erosion during peak surge slots.",
            f"Merchant discontent over steep take-rates driving partners toward direct ordering alternatives.",
            f"Automated chatbot refund friction driving negative consumer review sentiment on social channels.",
        ]
    else:
        pain_points = [
            PainPoint(
                category="Pricing & Opaque Add-on Fees",
                summary=f"Customers report unexpected tier upgrades, seat minimums, and steep renewal price hikes from {clean_name}.",
                evidence_quote=(
                    f'"Renewal quote jumped 35% with zero added capability, and basic onboarding '
                    f'was moved behind an expensive enterprise tier." — Verified User Review'
                ),
            ),
            PainPoint(
                category="Customer Support & Resolution Delays",
                summary=f"Slow response times and tiered ticketing queues create escalation bottlenecks for mid-market teams.",
                evidence_quote=(
                    f'"Critical integration ticket was stalled for 4 days before a senior engineer '
                    f'replied. High price tag doesn\'t match the support level." — Industry Community Thread'
                ),
            ),
            PainPoint(
                category="Integration & Workflow Complexity",
                summary=f"Complex legacy setup and rigid workflows frustrate users seeking fast, modern deployment.",
                evidence_quote=(
                    f'"Setup took 6 weeks instead of the promised 48 hours. Our team is actively '
                    f'evaluating faster self-serve alternatives to {clean_name}." — Community Review'
                ),
            ),
        ]
        seo_pages = [
            f"https://{clean_domain}/pricing-plans",
            f"https://{clean_domain}/solutions-overview",
            f"https://{clean_domain}/customer-onboarding-guide",
            f"https://{clean_domain}/product-security-compliance",
        ]
        pricing_text = (
            f"Tiered subscription model with opaque custom enterprise pricing. Core capabilities are "
            f"locked behind annual commitments with additional fees for seats, priority support, and API volume."
        )
        vulnerabilities = [
            f"High customer churn vulnerability to transparent, lower-cost pricing tiers that eliminate mandatory annual lock-ins.",
            f"Under-invested Customer Success hiring (only 5 open roles vs. 18 in Engineering), creating onboarding and refund bottlenecks.",
            f"Slow release velocity on top requested workflows due to complex legacy architecture.",
            f"Heavy dependency on top 20% high-ACV enterprise accounts leaving mid-market cohorts underserved.",
        ]

    return CompetitorXRay(
        company_name=clean_name,
        domain=clean_domain,
        hiring_by_dept={
            "Engineering & Cloud Infrastructure": 18,
            "Product & Enterprise Solutions": 12,
            "Sales & Strategic Partnerships": 9,
            "Customer Success & Trust": 5,
            "Growth & Performance Marketing": 4,
        },
        predicted_rd_initiatives=[
            f"AI-assisted automation workflows for enterprise retention (inferred from {clean_name}'s Solutions & ML roles).",
            f"Unified multi-tenant dashboard & compliance reporting tier for mid-market accounts.",
            f"Self-serve onboarding & migration toolkit to shorten customer time-to-value.",
            f"Expanded third-party API ecosystem to defend against agile point-solution competitors.",
        ],
        top_pain_points=pain_points,
        recent_seo_pages=seo_pages,
        pricing_summary=pricing_text,
        core_vulnerabilities=vulnerabilities,
    )


def get_mock_wargame_turn(
    turn_number: int,
    user_move: str,
    company_name: str = "Competitor",
) -> WargameTurn:
    """Return a realistic WargameTurn response tailored to the user's strategic move and target company."""
    move_lower = user_move.lower()
    co = company_name.strip() or "Competitor"

    if any(k in move_lower for k in ("tier", "cost", "price", "undercut", "fee", "free", "discount")):
        live_news = [
            f"Industry Report: 42% of B2B/tech buyers actively reviewing vendor contracts to eliminate hidden seat and platform fees.",
            f"Market Intelligence: {co} faces margin scrutiny as competitors introduce transparent lower-cost tiers.",
        ]
        monologue = (
            f"They're attacking our exact margin buffer with this pricing move. We rely on our enterprise tier pricing "
            f"to offset high customer acquisition costs. If we immediately match their price cut, our quarterly revenue targets "
            f"will suffer. I can't trigger a broad price war, so we must respond with bundled feature incentives and multi-year loyalty locks."
        )
        counter_move = (
            f"Within 48 hours: Deploy an executive retention package for at-risk accounts featuring a 60-day price-match "
            f"guarantee, complimentary migration credits, and a dedicated Customer Success sprint to lock in renewals."
        )
        threat = 8
    elif any(k in move_lower for k in ("workflow", "feature", "review", "missing", "fix", "product", "bug")):
        live_news = [
            f"Software Digest: Modern point solutions gain market share by solving the #1 workflow frustration in legacy tools.",
            f"Tech Review: User satisfaction surveys highlight self-serve setup and fast time-to-value as top buyer priorities.",
        ]
        monologue = (
            f"This hits a sensitive nerve. Our engineering backlog is tied up in core infrastructure scaling, so we cannot "
            f"re-architect that missing workflow in 48 hours. If their campaign gains momentum, our negative reviews will trigger "
            f"a wave of trial drop-offs. We need to pre-empt their narrative with an accelerated beta rollout and roadmap commitment."
        )
        counter_move = (
            f"Within 48 hours: Fast-track our automated workflow wizard into early access for top mid-market accounts, "
            f"backed by hands-on engineering support and a competitive comparison webinar highlighting our platform depth."
        )
        threat = 7
    elif any(k in move_lower for k in ("migration", "switch", "cohort", "onboard", "transfer", "churn")):
        live_news = [
            f"GTM Pulse: Frictionless 1-click migration campaigns deliver 3x higher switching velocity against legacy incumbents.",
            f"Enterprise Insights: Customers prioritize seamless data portability when evaluating challenger platforms.",
        ]
        monologue = (
            f"A direct switcher play is dangerous for us. It takes weeks for our legal and onboarding teams to counter custom proposals, "
            f"and if they make data migration effortless, they will peel off our churn-risk cohorts. I need to aggressively defend "
            f"our customer base with immediate contract renewal rebates and platform stickiness incentives."
        )
        counter_move = (
            f"Within 48 hours: Announce a dedicated customer loyalty upgrade bundle with waived platform fees, exclusive "
            f"API throughput boosts, and direct executive sponsorship for accounts reaching renewal windows."
        )
        threat = 6
    else:
        live_news = [
            f"Market Monitor: Competitive intensity increases as challenger platforms deploy targeted go-to-market plays against {co}.",
            f"Industry Brief: Buyers increasingly demand transparent terms and rapid deployment from modern vendors.",
        ]
        monologue = (
            f"They just launched: '{user_move[:85]}'. Our current organizational focus and operational bandwidth mean we cannot "
            f"fight on every front at once. We need to defend our core revenue engine while neutralizing their immediate narrative."
        )
        counter_move = (
            f"Within 48 hours: Launch a targeted competitive defense campaign across search and social channels in our key customer "
            f"segments, emphasizing our enterprise reliability and comprehensive SLA guarantees."
        )
        threat = min(9, 5 + (turn_number % 4))

    return WargameTurn(
        turn_number=turn_number,
        user_move=user_move,
        live_news_used=live_news,
        twin_internal_monologue=monologue,
        twin_counter_move=counter_move,
        threat_level=threat,
    )


def get_mock_battlecard(
    xray: CompetitorXRay | None = None,
    history: list[WargameTurn] | None = None,
) -> Battlecard:
    """Return a realistic post-wargame Battlecard for defeating the competitor."""
    target_name = xray.company_name if xray else "Target Competitor"
    turns_played = len(history) if history else 0

    base_prob = 74 + min(12, turns_played * 3)

    return Battlecard(
        win_probability=min(92, base_prob),
        executive_verdict=(
            f"{target_name} is structurally constrained between enterprise commitments and rigid pricing tiers. "
            f"Attacking their support escalation bottlenecks and opaque renewal costs—rather than trying to compete "
            f"on legacy feature breadth—yields the highest customer switching velocity at a highly sustainable CAC."
        ),
        exploitable_blind_spots=[
            f"Pricing & Renewal Friction: Opaque tier upgrades and unexpected renewal price hikes alienate cost-conscious buyers.",
            f"Support Bottleneck: Stretched customer success hiring creates escalation delays for mid-market accounts.",
            f"Deployment Drag: Multi-week implementation cycles leave {target_name} open to agile, 1-click self-serve rivals.",
            f"Feature Sprawl: Complex monolithic architecture slows down their ability to respond to sharp point-solution plays.",
        ],
        counter_ad_headlines=[
            f"Zero Hidden Add-ons. Transparent Pricing. Switch from {target_name} in 15 Minutes.",
            f"Why Pay 35% More on Renewal? The Modern, Agile Alternative to {target_name}.",
            f"Migrate from {target_name} with Zero Downtime — We Handle the Full Data Transfer.",
        ],
        landing_page_hook=(
            f"Tired of surprise renewal hikes and endless support tickets with {target_name}? "
            f"Get fully onboarded in 24 hours with transparent pricing, zero lock-in, and 30% lower TCO."
        ),
        immediate_next_steps=[
            f"Launch geo-targeted search ads capturing high-intent '{target_name} alternative' and 'pricing' keywords.",
            f"Deploy an interactive TCO calculator comparing real contract costs side-by-side with {target_name}.",
            f"Offer a 1-click migration guarantee with 30 days of risk-free parallel running to remove switching risk.",
            f"Target {target_name}'s churn-risk cohorts with dedicated onboarding credits and executive migration support.",
        ],
    )


def get_mock_raw_signals(
    company_name: str = "Acme Corp",
    domain: str = "acme.com",
) -> dict:
    """Return realistic mock raw signals covering all 5 Scrapingdog Intelligence Pillars."""
    clean_name = company_name.strip() or "Target Competitor"
    clean_domain = domain.strip() or "target.com"

    roles = [
        {"job_position": "Staff Distributed Systems Engineer", "source": "LinkedIn Jobs", "company_name": clean_name},
        {"job_position": "Senior Backend Infrastructure Engineer (Go/Rust)", "source": "Google Jobs (Portals)", "company_name": clean_name},
        {"job_position": "Principal ML & Search Relevance Engineer", "source": "Direct Careers & ATS (Greenhouse)", "company_name": clean_name},
        {"job_position": "Director of Product Management - Enterprise Security", "source": "LinkedIn Jobs", "company_name": clean_name},
        {"job_position": "Lead Solutions Architect - Mid-Market Accounts", "source": "Google Jobs (Portals)", "company_name": clean_name},
        {"job_position": "Senior Enterprise Customer Success Lead", "source": "LinkedIn Jobs", "company_name": clean_name},
        {"job_position": "Workplace Health & Regulatory Compliance Counsel", "source": "Direct Careers & ATS (Lever)", "company_name": clean_name},
        {"job_position": "Head of Last-Mile Fulfillment & Operations Optimization", "source": "LinkedIn Jobs", "company_name": clean_name},
        {"job_position": "Senior Performance Marketing & Paid Acquisition Lead", "source": "Google Jobs (Portals)", "company_name": clean_name},
        {"job_position": "Staff Site Reliability Engineer (Kubernetes/AWS)", "source": "LinkedIn Jobs", "company_name": clean_name},
    ]

    nl = clean_name.lower()
    if "amazon" in nl:
        stock_price = "$257.33"
        stock_mov = "+1.85% (Today)"
        stock_exch = "NASDAQ"
        size = "10,001+ employees"
        total_jobs = 14
    elif "microsoft" in nl:
        stock_price = "$415.50"
        stock_mov = "+0.75% (Today)"
        stock_exch = "NASDAQ"
        size = "10,001+ employees"
        total_jobs = 12
    elif "apple" in nl:
        stock_price = "$235.20"
        stock_mov = "+1.12% (Today)"
        stock_exch = "NASDAQ"
        size = "10,001+ employees"
        total_jobs = 15
    elif "zomato" in nl:
        stock_price = "₹260.40"
        stock_mov = "+3.40% (Today)"
        stock_exch = "NSE"
        size = "5,001-10,000 employees"
        total_jobs = 18
    elif "swiggy" in nl:
        stock_price = "Quote unavailable (demo)"
        stock_mov = ""
        stock_exch = "NSE: SWIGGY"
        size = "5,000+ employees (verify before demo)"
        total_jobs = 20
    elif any(k in nl for k in ["zepto", "blinkit", "instamart"]):
        stock_price = "Private Venture ($5.0B)"
        stock_mov = "Series G Valuation"
        stock_exch = "Private / VC-Backed"
        size = "1,001-5,000 employees"
        total_jobs = 24
    else:
        stock_price = "$68.50"
        stock_mov = "+1.40% (Today)"
        stock_exch = "NASDAQ"
        size = "500-1,000 employees"
        total_jobs = len(roles)

    return {
        "company_name": clean_name,
        "domain": clean_domain,
        "jobs": roles,
        "jobs_breakdown": {
            "google_jobs_count": max(1, total_jobs // 3),
            "linkedin_jobs_count": max(1, total_jobs // 2),
            "ats_count": max(1, total_jobs - (total_jobs // 3) - (total_jobs // 2)),
            "total_jobs_count": total_jobs,
        },
        "firmographics": {
            "company_size": size,
            "followers": "48,500+ followers",
            "headquarters": "Bengaluru, India" if "swiggy" in nl else "San Francisco, CA / Bengaluru",
            "industry": "Food Delivery & Quick Commerce" if "swiggy" in nl else "Software & Internet Technology",
            "specialties": ["Enterprise Platforms", "Cloud Infrastructure", "Real-Time Automation"],
            "tagline": f"Delivering modern enterprise operations and automated workflows.",
        },
        "stocks": {
            "status": "Publicly Traded" if "Private" not in stock_price else "Private Company",
            "price": stock_price,
            "price_movement": stock_mov,
            "exchange": stock_exch,
            "key_stats": {"Market Cap": "$4.5B", "P/E": "32.4", "Volume": "2.1M"},
        },
        "market_health": {
            "status": "Publicly Traded" if "Private" not in stock_price else "Private Company",
            "price": stock_price,
            "price_movement": stock_mov,
            "exchange": stock_exch,
            "key_stats": {"Market Cap": "$4.5B", "P/E": "32.4", "Volume": "2.1M"},
        },
        "scrape": (
            f"### {clean_name} Pricing & Fees (Captured via Dynamic JS Scraper)\n\n"
            f"- **Base Delivery Fee**: ₹25 - ₹45 (Varies by distance and weather surge)\n"
            f"- **Platform Handling Fee**: ₹6 - ₹10 per order\n"
            f"- **VIP / Gold Membership**: ₹149 for 3 months (Free delivery on orders above ₹199)\n"
            f"- **Restaurant Partner Commission**: 18% - 25% take-rate per fulfilled order\n\n"
            f"Note: Packaging fees set directly by merchant partners."
        ) if any(k in nl for k in ("swiggy", "zomato", "zepto", "blinkit", "instamart")) else (
            f"### {clean_name} Pricing & Plans (Captured via Dynamic JS Scraper)\n\n"
            f"- **Starter Tier**: $49/seat/mo (Up to 5 seats, standard support)\n"
            f"- **Pro Growth Tier**: $149/seat/mo (Advanced workflow engine, 99.9% SLA)\n"
            f"- **Enterprise Custom Tier**: Contact Sales (Annual contract minimum $25,000, dedicated CSM)\n\n"
            f"Note: Add-on platform support and custom API throughput billed separately."
        ),
        "pricing_scrape": (
            f"### {clean_name} Pricing & Fees (Captured via Dynamic JS Scraper)\n\n"
            f"- **Base Delivery Fee**: ₹25 - ₹45 (Varies by distance and weather surge)\n"
            f"- **Platform Handling Fee**: ₹6 - ₹10 per order\n"
            f"- **VIP / Gold Membership**: ₹149 for 3 months (Free delivery on orders above ₹199)\n"
            f"- **Restaurant Partner Commission**: 18% - 25% take-rate per fulfilled order\n\n"
            f"Note: Packaging fees set directly by merchant partners."
        ) if any(k in nl for k in ("swiggy", "zomato", "zepto", "blinkit", "instamart")) else (
            f"### {clean_name} Pricing & Plans (Captured via Dynamic JS Scraper)\n\n"
            f"- **Starter Tier**: $49/seat/mo (Up to 5 seats, standard support)\n"
            f"- **Pro Growth Tier**: $149/seat/mo (Advanced workflow engine, 99.9% SLA)\n"
            f"- **Enterprise Custom Tier**: Contact Sales (Annual contract minimum $25,000, dedicated CSM)\n\n"
            f"Note: Add-on platform support and custom API throughput billed separately."
        ),
        "google_shopping": [
            {"title": f"{clean_name} Enterprise License (Annual)", "price": "$2,400/yr", "source": "Direct"},
            {"title": f"{clean_name} Team Edition (Per Seat)", "price": "$49/mo", "source": "Platform Store"},
        ],
        "news": [
            {"title": f"{clean_name} Faces Stiff Margin Competition as Challengers Introduce Transparent Pricing"},
            {"title": f"Enterprise Buyer Survey: 40% of IT Procurement Teams Scrutinizing Add-on Fees"},
        ],
        "complaints": [
            {
                "title": f"[Demo sample] Reddit: Surge delivery fees and platform surcharges with {clean_name}",
                "snippet": f"Extra handling fee and rain surge added ₹60 to the bill unexpectedly. Looking for alternatives to {clean_name}.",
                "link": "https://reddit.com/r/india/comments/example_delivery_fees",
            },
            {
                "title": f"[Demo sample] Trustpilot: Order delayed over 50 minutes and cold delivery",
                "snippet": f"Delivery partner was assigned late and customer support kept looping automated bots with no refunds.",
                "link": "https://trustpilot.com/review/example_delivery",
            },
            {
                "title": f"[Demo sample] MouthShut: Restaurant commission disputes and missing item refund denial",
                "snippet": f"Missing items from order were declined for refund by the automated bot. Support tickets go in circles.",
                "link": "https://mouthshut.com/review/example_food",
            },
        ] if any(k in nl for k in ("swiggy", "zomato", "zepto", "blinkit", "instamart")) else [
            {
                "title": f"[Demo sample] Reddit: Surprise renewal fee spike with {clean_name}",
                "snippet": f"Our renewal jumped 35% without any new capability. Looking for modern alternatives to {clean_name}.",
                "link": "https://reddit.com/r/software/comments/example1",
            },
            {
                "title": f"[Demo sample] Trustpilot: Terrible escalation response times",
                "snippet": f"Support tickets take 3-4 days to reach a live senior technician. High price tag doesn't match the service.",
                "link": "https://trustpilot.com/review/example2",
            },
            {
                "title": f"[Demo sample] MouthShut: Rigid contracts and opaque minimums",
                "snippet": f"Forced annual contract locks when our business needed monthly flexibility.",
                "link": "https://mouthshut.com/review/example3",
            },
        ],
        "seo": [
            f"https://{clean_domain}/deals-and-offers",
            f"https://{clean_domain}/delivery-partner-onboarding",
            f"https://{clean_domain}/restaurant-partner-signup",
            f"https://{clean_domain}/faq-order-refunds",
        ] if any(k in nl for k in ("swiggy", "zomato", "zepto", "blinkit", "instamart")) else [
            f"https://{clean_domain}/enterprise-pricing-plans",
            f"https://{clean_domain}/solutions-overview",
            f"https://{clean_domain}/customer-onboarding-guide",
            f"https://{clean_domain}/product-security-compliance",
        ],
    }

