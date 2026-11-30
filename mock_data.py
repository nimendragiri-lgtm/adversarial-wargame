"""Standalone mock data for the Adversarial Wargame & Competitive Intelligence UI.

Provides realistic sample Pydantic objects (CompetitorXRay, WargameTurn, Battlecard)
modeled around Zepto (zeptonow.com) so the Streamlit war-room UI can be tested
with zero API credits.
"""

from schemas import Battlecard, CompetitorXRay, PainPoint, WargameTurn


def get_mock_xray(
    company_name: str = "Zepto",
    domain: str = "zeptonow.com",
) -> CompetitorXRay:
    """Return a realistic CompetitorXRay object (defaulting to Zepto)."""
    clean_name = company_name.strip() or "Zepto"
    clean_domain = domain.strip() or "zeptonow.com"

    return CompetitorXRay(
        company_name=clean_name,
        domain=clean_domain,
        hiring_by_dept={
            "Supply Chain & Dark Store Ops": 42,
            "Backend & Distributed Systems": 27,
            "Growth & Performance Marketing": 19,
            "Data Science & Pricing ML": 14,
            "Category Management (Non-Grocery)": 11,
            "Customer Experience & Trust": 6,
        },
        predicted_rd_initiatives=[
            "Dynamic surge-pricing engine per micro-zone (inferred from 14 Pricing ML & Geospatial roles).",
            "30-minute high-margin electronics & beauty vertical ('Zepto Café / Electronics' dark-store SKU expansion).",
            "Automated dark-store inventory replenishment & spoilage prediction using computer vision.",
            "B2B / Kirana wholesale fulfillment tier to amortize off-peak dark-store lease costs.",
        ],
        top_pain_points=[
            PainPoint(
                category="Hidden Fees & Checkout Friction",
                summary="Users report unpredictable handling charges, rain fees, and small-cart surcharges appearing at the final checkout step.",
                evidence_quote=(
                    '"Order was ₹199, then ₹35 handling fee + ₹25 rain surge when it wasn\'t even raining '
                    'in Koramangala. Switched back to BigBasket for planned baskets." — r/bangalore'
                ),
            ),
            PainPoint(
                category="Fresh Produce & Cold-Chain Quality",
                summary="High 10-minute speed comes at the expense of bruised produce and melted dairy during afternoon peak slots.",
                evidence_quote=(
                    '"Delivered in 9 minutes flat, but the tomatoes were crushed under heavy tetra packs '
                    'and the ice cream was half-melted." — Play Store Review (2★)'
                ),
            ),
            PainPoint(
                category="Customer Support & Refund Delays",
                summary="Automated bot loops for missing or damaged items frustrate high-AOV repeat subscribers.",
                evidence_quote=(
                    '"Missing ₹420 olive oil bottle, chatbot offered ₹40 coupon instead of a refund. '
                    'Took 3 days on X/Twitter to get resolved." — X/Twitter Thread'
                ),
            ),
        ],
        recent_seo_pages=[
            f"https://{clean_domain}/zepto-pass-membership-benefits",
            f"https://{clean_domain}/10-minute-electronics-delivery-mumbai-bangalore",
            f"https://{clean_domain}/zepto-cafe-fresh-snacks-menu",
            f"https://{clean_domain}/midnight-grocery-delivery-delhi-ncr",
        ],
        pricing_summary=(
            "Zepto Pass (₹19–₹99/month intro tiers) waives delivery fees above ₹99–₹199, "
            "offset by dynamic handling fees (₹10–₹35), peak-hour/rain surcharges, and aggressive "
            "private-label margin capture on staples and Zepto Café items."
        ),
        core_vulnerabilities=[
            "Unit economics sensitivity: Dark-store lease + rider incentives leave <3% contribution margin on sub-₹250 baskets.",
            "High customer churn sensitivity to surprise checkout fees ('handling + surge' fatigue among metro power users).",
            "Under-invested Customer Experience & Trust hiring (only 6 open roles vs. 42 in Ops), creating refund-escalation bottlenecks.",
            "Category expansion stretch: Pushing electronics & café SKUs increases dark-store SKU complexity and picking errors.",
        ],
    )


_PRESET_TURN_TEMPLATES: dict[str, dict] = {
    "undercut_fees": {
        "live_news_used": [
            "Economic Times: Quick-commerce platforms face user backlash over rising 'handling & platform fees' in Tier-1 metros.",
            "Mint: Zepto ramps up dark-store count ahead of festive quarter while targeting EBITDA breakeven per store.",
        ],
        "twin_internal_monologue": (
            "Damn it — they're attacking our exact margin buffer. We rely on that ₹15–₹30 handling fee "
            "to subsidize rider payouts on sub-₹300 baskets. If we match zero-fee unconditionally, our "
            "contribution margin per dark store drops negative overnight. I can't bleed cash in Bengaluru "
            "and Mumbai right before our next investor check-in, so I have to counter with bundled pass "
            "lock-in rather than a naked fee cut."
        ),
        "twin_counter_move": (
            "Within 48 hours: Launch a flash 'Zepto Pass ₹1 for 30 Days' retention blitz targeted via push "
            "notification at churn-risk metro cohorts, paired with free Zepto Café add-on vouchers on "
            "baskets above ₹399 to protect AOV without dropping handling fees for non-pass users."
        ),
        "threat_level": 8,
    },
    "freshness_guarantee": {
        "live_news_used": [
            "Inc42: Consumer surveys show produce quality & cold-chain trust overtaking 10-minute speed as top retention driver.",
            "Moneycontrol: Rival quick-commerce players pilot temperature-controlled last-mile pouches in Delhi NCR.",
        ],
        "twin_internal_monologue": (
            "This hits a nerve. Our Ops team is stretched thin opening 42-role dark store expansions, "
            "and our CX hiring is way behind. If they guarantee no-questions-asked instant refunds and "
            "cold-chain freshness, our 2-star Play Store reviews on crushed produce will go viral in "
            "comparison threads. We can't fix dark-store packing SOPs in 48 hours, so we have to buy "
            "goodwill with automated instant-credit rules."
        ),
        "twin_counter_move": (
            "Within 48 hours: Deploy an emergency 'Instant No-Questions Refund' rule for produce/dairy "
            "claims under ₹300 for Pass holders, and roll out influencer comparison reels highlighting "
            "8-minute average delivery speed vs. competitor wait times."
        ),
        "threat_level": 7,
    },
    "b2b_kirana_alliance": {
        "live_news_used": [
            "Business Standard: Quick-commerce dark stores face zoning & local merchant pushback in dense residential pockets.",
            "YourStory: Hyperlocal brands test 20-minute scheduled slots to cut rider idle time during 2–5 PM lulls.",
        ],
        "twin_internal_monologue": (
            "Smart move on their part, but it takes weeks to onboard local kiranas with reliable "
            "real-time inventory sync. Still, if they lock up neighborhood exclusivity or win local "
            "merchant goodwill, it slows down our new dark-store lease approvals. I'll pre-empt their "
            "narrative with a massive brand-partnership drop and lock in FMCG co-op marketing spend."
        ),
        "twin_counter_move": (
            "Within 48 hours: Announce exclusive 10-minute launch partnerships with 3 top D2C snack/beauty "
            "brands and flood performance ad auctions on competitor brand keywords in top 5 pin codes."
        ),
        "threat_level": 5,
    },
}


def get_mock_wargame_turn(turn_number: int, user_move: str) -> WargameTurn:
    """Return a realistic WargameTurn response tailored to the user's strategic move."""
    move_lower = user_move.lower()

    if any(k in move_lower for k in ("fee", "handling", "zero", "price", "undercut", "free delivery")):
        tpl = _PRESET_TURN_TEMPLATES["undercut_fees"]
    elif any(k in move_lower for k in ("fresh", "produce", "refund", "quality", "cold", "guarantee")):
        tpl = _PRESET_TURN_TEMPLATES["freshness_guarantee"]
    elif any(k in move_lower for k in ("kirana", "b2b", "partner", "alliance", "slot", "scheduled")):
        tpl = _PRESET_TURN_TEMPLATES["b2b_kirana_alliance"]
    else:
        tpl = {
            "live_news_used": [
                "Economic Times: Quick-commerce battle intensifies as rivals target high-AOV metro households.",
                "Livemint: Investors scrutinize dark-store unit economics and customer acquisition payback periods.",
            ],
            "twin_internal_monologue": (
                f"They just played: '{user_move[:90]}'. Our current dark-store expansion (42 open Ops roles) "
                "and thin CX bench mean we cannot fight a two-front war on both margin and service quality. "
                "I need to defend our core 10-minute speed moat while protecting AOV above ₹350."
            ),
            "twin_counter_move": (
                "Within 48 hours: Trigger targeted ₹75 cashback on ₹499+ baskets in overlapping pin codes "
                "and bid aggressively on high-intent Google/Meta search terms to blunt their campaign."
            ),
            "threat_level": min(9, 5 + (turn_number % 4)),
        }

    return WargameTurn(
        turn_number=turn_number,
        user_move=user_move,
        live_news_used=tpl["live_news_used"],
        twin_internal_monologue=tpl["twin_internal_monologue"],
        twin_counter_move=tpl["twin_counter_move"],
        threat_level=tpl["threat_level"],
    )


def get_mock_battlecard(
    xray: CompetitorXRay | None = None,
    history: list[WargameTurn] | None = None,
) -> Battlecard:
    """Return a realistic post-wargame Battlecard for defeating the competitor."""
    target_name = xray.company_name if xray else "Zepto"
    turns_played = len(history) if history else 0

    # Slightly boost win probability if user ran multiple wargame turns
    base_prob = 74 + min(12, turns_played * 3)

    return Battlecard(
        win_probability=min(92, base_prob),
        executive_verdict=(
            f"{target_name} is structurally over-extended between aggressive dark-store expansion "
            "(42 Ops roles) and margin-repair via checkout handling/surge fees. Attacking their "
            "fee transparency and produce/refund trust—rather than trying to out-burn them on "
            "8-minute delivery speed—yields the highest customer switching velocity at sustainable CAC."
        ),
        exploitable_blind_spots=[
            "Checkout Fee Fatigue: Hidden handling + rain surcharges alienate repeat metro households on ₹200–₹400 baskets.",
            "CX Bottleneck: Only 6 open CX/Trust roles means refund escalations stay slow, creating high viral-churn risk.",
            "Freshness vs. Speed Tradeoff: Packing for sub-10-minute dispatch causes crushed produce and melted cold-chain items.",
            "Dark-Store SKU Bloat: Expanding into electronics & café items stretches picker accuracy during 6–9 PM peaks.",
        ],
        counter_ad_headlines=[
            "Zero Handling Fees. Zero Rain Surprises. Just Honest Grocery Pricing.",
            "Delivered Fresh, Not Crushed in 9 Minutes — Instant No-Questions Refunds.",
            "Stop Paying ₹45 in 'Mystery Fees' on a ₹200 Basket. Switch in 30 Seconds.",
        ],
        landing_page_hook=(
            "Tired of a ₹199 cart turning into ₹260 at checkout? Lock in 0% handling fees forever "
            "and get 100% cold-chain guaranteed produce—or your entire basket is free."
        ),
        immediate_next_steps=[
            "Launch geo-fenced Meta & Google Search ads in top 10 overlapping metro pin codes using the Zero-Fee headline.",
            "Publish an interactive 'Checkout Fee Calculator' landing page comparing real final-cart totals side-by-side.",
            "Enable 1-click instant wallet refunds for any produce/dairy issue under ₹350 to weaponize trust.",
            "Target Zepto Pass churn cohorts with a 60-day price-match & zero-handling-fee welcome bundle.",
        ],
    )
