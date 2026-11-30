from pydantic import BaseModel, Field

class PainPoint(BaseModel):
    category: str = Field(description="e.g., Pricing, Delivery Speed, Customer Support")
    summary: str
    evidence_quote: str

class CompetitorXRay(BaseModel):
    company_name: str
    domain: str
    hiring_by_dept: dict[str, int] = Field(description="Department name -> open role count")
    predicted_rd_initiatives: list[str] = Field(description="Secret features inferred from job descriptions")
    top_pain_points: list[PainPoint]
    recent_seo_pages: list[str]
    pricing_summary: str
    core_vulnerabilities: list[str] = Field(description="Strict weaknesses the AI Twin cannot ignore")

class WargameTurn(BaseModel):
    turn_number: int
    user_move: str
    live_news_used: list[str]
    twin_internal_monologue: str = Field(description="Why the rival CEO is panicked or confident based on real constraints")
    twin_counter_move: str = Field(description="Concrete retaliatory action within 48 hours")
    threat_level: int = Field(ge=1, le=10)

class Battlecard(BaseModel):
    win_probability: int = Field(ge=0, le=100)
    executive_verdict: str
    exploitable_blind_spots: list[str]
    counter_ad_headlines: list[str]
    landing_page_hook: str
    immediate_next_steps: list[str]