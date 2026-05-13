"""Filter Engine — layered ICP filter: hard rules → reasoning formulas → LLM (fallback)."""
from __future__ import annotations
from dataclasses import dataclass, field
import re
from .llm_provider import get_llm_provider, LLMProvider


# Aliases used by both Layer 1 and Layer 2 for industry matching.
# "/" in a field value means OR — e.g. "SaaS/Tech" matches either.
INDUSTRY_ALIASES = {
    "saas":       ["saas", "software as a service", "software platform", "cloud software"],
    "ecommerce":  ["e-commerce", "ecommerce", "online store", "d2c", "ecom", "e-commerce platform"],
    "fintech":    ["fintech", "financial technology", "financial services", "payments", "insurtech"],
    "healthtech": ["healthtech", "digital health", "health technology", "healthcare", "medtech"],
    "marketing":  ["marketing", "marketing tech", "martech", "advertising", "marketing platform"],
    "devtools":   ["developer tools", "devtools", "developer platform", "dev platform", "developer tools"],
    "logistics":  ["logistics", "supply chain", "freight", "shipping", "warehousing"],
    "ecommerce retail": ["ecommerce", "e-commerce", "online retail", "d2c brand"],
}


def _split_tokens(raw: str) -> list[str]:
    """Split on commas and slashes — 'SaaS/Tech, Healthcare' → ['saas','tech','healthcare']."""
    tokens = []
    for part in (raw or "").split(","):
        for token in part.split("/"):
            t = token.strip().lower()
            if t:
                tokens.append(t)
    return tokens


def _matches_alias(token: str) -> list[str]:
    """Return alias keywords for an industry token, or [token] itself if no alias."""
    key = token.lower().strip()
    if key in INDUSTRY_ALIASES:
        return INDUSTRY_ALIASES[key]
    return [key]


def _industry_matches(text_lower: str, tokens: list[str]) -> tuple[bool, str]:
    """
    Check if any industry token (or its aliases) appears in text.
    Returns (matched, matched_token).
    """
    for token in tokens:
        for variant in _matches_alias(token):
            if variant in text_lower:
                return True, variant
    return False, ""


def parse_icp_raw_text(raw: str) -> dict:
    """
    Extract structured ICP fields from free-form raw text.
    Zero tokens — pure regex + keyword heuristics.
    Only augments fields that are still empty in the target ICPConfig.
    """
    lower = raw.lower()
    extracted = {
        "industries": [],
        "exclude_industries": [],
        "countries": [],
        "include_title_keywords": [],
    }

    # ── Industries ─────────────────────────────────────────────────────────────
    industry_signals = [
        ("saas",            ["saas", "software as a service", "cloud software"]),
        ("tech",            ["tech", "technology company", "tech company"]),
        ("ecommerce",       ["ecommerce", "e-commerce", "online store", "d2c", "ecom"]),
        ("fintech",         ["fintech", "financial services", "financial technology", "payments"]),
        ("healthcare",      ["healthcare", "health tech", "digital health", "medtech"]),
        ("marketing",       ["marketing", "martech", "advertising", "marketing agency"]),
        ("consulting",      ["consulting", "consultancy", "management consulting"]),
        ("real estate",     ["real estate", "proptech", "real estate tech"]),
        ("education",       ["education", "edtech", "e-learning", "online learning"]),
        ("manufacturing",   ["manufacturing", "industrial", "manufacturing company"]),
        ("logistics",       ["logistics", "supply chain", "freight", "shipping"]),
        ("media",           ["media", "entertainment", "content platform"]),
        ("professional services", ["professional services", "professional services firm"]),
    ]
    for ind_key, variants in industry_signals:
        if any(v in lower for v in variants):
            extracted["industries"].append(ind_key)

    # Negation signals for exclusions
    excluded_industry_signals = [
        ("government",      ["government", "public sector", "government agency"]),
        ("non-profit",      ["non-profit", "nonprofit", "charity", "ngo"]),
        ("education-k12",   ["k-12", "k12", "primary school", "secondary school"]),
        ("legal",           ["legal services", "law firm", "law practice"]),
        ("construction",    ["construction", "building company", "contractor"]),
        ("hospitality",     ["hospitality", "hotel", "restaurant", "food service"]),
    ]
    for ind_key, variants in excluded_industry_signals:
        if any(v in lower for v in variants):
            extracted["exclude_industries"].append(ind_key)

    # ── Countries ──────────────────────────────────────────────────────────────
    country_map = {
        "us": "US", "usa": "US", "united states": "US", "america": "US",
        "uk": "UK", "united kingdom": "UK", "britain": "UK",
        "ca": "CA", "canada": "CA",
        "au": "AU", "australia": "AU",
        "de": "DE", "germany": "DE", "deutschland": "DE",
        "fr": "FR", "france": "FR",
        "nl": "NL", "netherlands": "NL", "holland": "NL",
        "se": "SE", "sweden": "SE",
        "no": "NO", "norway": "NO",
        "dk": "DK", "denmark": "DK",
        "sg": "SG", "singapore": "SG",
        "ae": "AE", "uae": "AE", "dubai": "AE",
        "in": "IN", "india": "IN",
        "br": "BR", "brazil": "BR",
        "cn": "CN", "china": "CN",
        "ru": "RU", "russia": "RU",
    }
    found_countries = set()
    for variant, code in country_map.items():
        if variant in lower:
            found_countries.add(code)
    extracted["countries"] = list(found_countries)

    # ── Title keywords ─────────────────────────────────────────────────────────
    title_signals = [
        "cto", "chief technology officer", "vp engineering", "vp eng",
        "ceo", "chief executive officer",
        "founder", "co-founder", "cofounder",
        "cmo", "chief marketing officer",
        "cfo", "chief financial officer",
        "cro", "chief revenue officer",
        "vp product", "head of product",
        "director of engineering", "director of sales",
        "senior engineer", "lead engineer",
        "growth lead", "head of growth",
        "marketing manager", "sales manager",
    ]
    for kw in title_signals:
        if kw in lower:
            extracted["include_title_keywords"].append(kw)

    # ── Company size ───────────────────────────────────────────────────────────
    size_ranges = re.findall(
        r"(\d+)\s*(?:-|–)\s*(\d+)\s*(?:employee|people|staff)?",
        raw, re.IGNORECASE
    )
    if size_ranges:
        sizes = [int(a) for a, b in size_ranges]
        extracted["company_size_min"] = min(sizes)
        extracted["company_size_max"] = max(int(b) for a, b in size_ranges)

    return extracted


@dataclass
class ICPConfig:
    """ICP rules from Vquil config."""
    industries: list[str] = field(default_factory=list)
    exclude_industries: list[str] = field(default_factory=list)
    company_size_min: int = 0
    company_size_max: int = 999999
    funding_stages: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    exclude_countries: list[str] = field(default_factory=list)
    include_title_keywords: list[str] = field(default_factory=list)
    exclude_title_keywords: list[str] = field(default_factory=list)
    exclude_companies: list[str] = field(default_factory=list)
    icp_raw_text: str = ""

    @classmethod
    def from_row(cls, row: dict) -> "ICPConfig":
        """Build ICPConfig from a Supabase row dict, parsing raw text automatically."""
        def _split(val):
            return [v.strip() for v in (val or "").split(",") if v.strip()]

        industries     = _split_tokens(row.get("industries", ""))
        excl_industries = _split_tokens(row.get("exclude_industries", ""))
        countries      = _split(row.get("countries", ""))
        excl_countries = _split(row.get("exclude_countries", ""))
        title_kw       = _split(row.get("include_title_keywords", ""))
        excl_title_kw  = _split(row.get("exclude_title_keywords", ""))
        excl_companies = _split(row.get("exclude_companies", ""))
        raw_text       = row.get("icp_raw_text", "") or ""

        # Parse raw text for any missing structured fields
        parsed = parse_icp_raw_text(raw_text)

        # Merge: explicit structured values take priority over raw-text extraction
        return cls(
            industries      = industries      or parsed.get("industries", []),
            exclude_industries = excl_industries or parsed.get("exclude_industries", []),
            countries       = countries       or parsed.get("countries", []),
            exclude_countries= excl_countries or [],   # exclusions should be explicit
            include_title_keywords = title_kw  or parsed.get("include_title_keywords", []),
            exclude_title_keywords = excl_title_kw,
            exclude_companies     = excl_companies,
            company_size_min = row.get("company_size_min", 0) or 0,
            company_size_max = row.get("company_size_max", 999999) or 999999,
            funding_stages   = _split(row.get("funding_stages", "")),
            icp_raw_text    = raw_text,
        )


@dataclass
class FilterResult:
    passed: bool
    reasoning: str
    signals: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    score: float = 0.0
    confidence: float = 0.0
    layer_reached: str = ""  # "hard_rules" | "reasoning" | "llm"


@dataclass
class HardRuleResult:
    triggered: bool
    failed: bool
    reason: str
    blocker: str = ""


@dataclass
class ReasoningScore:
    dimension: str
    score: float          # 0.0 – 1.0
    evidence: list[str]   # snippets from text that contributed
    matched: bool


# ── Layer 1: Hard Rules ────────────────────────────────────────────────────────

def _apply_hard_rules(text: str, icp: ICPConfig) -> HardRuleResult | None:
    """
    Immediate fail/pass rules. Returns None if no hard rule triggered,
    otherwise returns HardRuleResult with the outcome.

    "/" in a field value means OR — e.g. "SaaS/Tech" is split to match either.
    Industry tokens also check aliases (saas → software as a service, etc.).
    """
    lower = text.lower()

    # FAIL: any excluded company name appears in text
    for company in icp.exclude_companies:
        if company and company.lower() in lower:
            return HardRuleResult(
                triggered=True, failed=True,
                reason=f"Excluded company '{company}' found in profile.",
                blocker="exclude_companies"
            )

    # FAIL: any excluded industry token (or alias) found
    # Split "/" → "SaaS/Tech" → ["saas","tech"]; also checks industry aliases
    excl_industry_tokens = _split_tokens(",".join(icp.exclude_industries))
    for token in excl_industry_tokens:
        if _industry_matches(lower, [token])[0]:
            return HardRuleResult(
                triggered=True, failed=True,
                reason=f"Excluded industry '{token}' found in profile.",
                blocker="exclude_industries"
            )

    # FAIL: any excluded title keyword found
    for kw in icp.exclude_title_keywords:
        if kw and kw.lower() in lower:
            return HardRuleResult(
                triggered=True, failed=True,
                reason=f"Excluded title keyword '{kw}' found in profile.",
                blocker="exclude_title_keywords"
            )

    # FAIL: any excluded country found
    for country in icp.exclude_countries:
        if country and country.lower() in lower:
            return HardRuleResult(
                triggered=True, failed=True,
                reason=f"Excluded country '{country}' found in profile.",
                blocker="exclude_countries"
            )

    return None


# ── Layer 2: Reasoning Formulas ───────────────────────────────────────────────

# Seniority tiers — ordered most → least relevant for B2B sales
SENIORITY_TIERS = [
    (["founder", "co-founder", "co founder", "founder &", "founder of"], 1.0),
    (["ceo", "chief executive", "president", "owner"], 0.95),
    (["cto", "chief technology", "chief product", "chief revenue", "cro", "cmo", "cfo", "chief"], 0.9),
    (["vp", "vice president", "svp", "evp"], 0.85),
    (["head of", "director of", "director,"], 0.8),
    (["senior manager", "senior director"], 0.75),
    (["manager", " lead", "lead of", "specialist", "consultant"], 0.6),
    (["associate", "assistant", "intern", "junior"], 0.3),
]


def _score_title(text: str, icp: ICPConfig) -> ReasoningScore:
    """Score how well the title matches ICP title keywords and seniority."""
    lower = text.lower()
    seniority_score = 0.0
    seniority_evidence = []

    for keywords, score in SENIORITY_TIERS:
        for kw in keywords:
            if kw in lower:
                seniority_score = max(seniority_score, score)
                seniority_evidence.append(kw)
                break

    # Match against ICP include_title_keywords
    matched_title_kw = [kw for kw in icp.include_title_keywords if kw and kw.lower() in lower]
    keyword_boost = min(0.2, 0.05 * len(matched_title_kw))

    score = min(1.0, seniority_score + keyword_boost)
    evidence = seniority_evidence + matched_title_kw
    return ReasoningScore(
        dimension="title",
        score=score,
        evidence=evidence,
        matched=seniority_score >= 0.6 or bool(matched_title_kw),
    )




def _score_industry(text: str, icp: ICPConfig) -> ReasoningScore:
    """Fuzzy industry match using keyword co-occurrence with job/profession terms."""
    lower = text.lower()

    # ICP industries as keyword sets — expand each token to its aliases
    industry_keywords: dict[str, list[str]] = {}
    for ind in icp.industries:
        industry_keywords[ind] = _matches_alias(ind)

    # Supplement with aliases keyed under their own name (for alias-only hits)
    for k, v in INDUSTRY_ALIASES.items():
        if k not in industry_keywords:
            industry_keywords[k] = v

    job_signals = [
        "founder", "ceo", "cto", "co-founder", "ceo of", "founder of", "building",
        "helping", "enabling", "empowering", "serving", "for", "at", "in",
    ]

    job_context = sum(1 for sig in job_signals if sig in lower)
    best_match = ""
    best_score = 0.0
    matched_aliases = []

    for industry, keywords in industry_keywords.items():
        hits = [kw for kw in keywords if kw in lower]
        if hits:
            # Score scales with context: isolated keyword = low confidence,
            # keyword near job signal = high confidence
            contextual_hits = sum(
                1 for kw in hits
                for sig in job_signals
                if f"{kw}" in lower or f"{sig} {kw}" in lower or f"{kw} {sig}" in lower
            )
            signal_bonus = min(0.2, 0.05 * contextual_hits)
            score = min(1.0, 0.5 + signal_bonus + 0.05 * job_context)
            if score > best_score:
                best_score = score
                best_match = industry
                matched_aliases = hits

    return ReasoningScore(
        dimension="industry",
        score=best_score,
        evidence=[f"{best_match} ({', '.join(matched_aliases)})"] if matched_aliases else [],
        matched=best_score >= 0.5,
    )


# Title role categories for scoring
ROLE_CATEGORIES = {
    "buyer":    ["founder", "ceo", "co-founder", "cto", "vp", "director", "head", "manager", "owner"],
    "influencer": ["marketer", "growth", "marketing", "content", "social media"],
    "reject":   ["investor", "vc", "analyst", "recruiter", "hr", "intern", "assistant"],
}


def _score_signals(text: str) -> ReasoningScore:
    """
    Score B2B intent signals found in posts / bio.
    """
    lower = text.lower()

    buyer_signals = [
        "revenue", "sales", "pipeline", "closed-won", "deal", "quota", "acquisition",
        "churn", "arr", "mrr", "enterprise", "predictable revenue", "outbound",
        "lead gen", "lead generation", "conversion", "growth", "saas",
        "founder", "cto", "ceo", "cmo", "cro", "vp of sales", "head of growth",
        "building", "scaling", "hiring", "team", "product", "launching",
        "pain point", "struggling", "challenge", "problem", "solution",
        "competitor", "替代", "vendor", "tool", "platform", "integration",
        "workflow", "automation", "efficiency", "process",
    ]

    # Count signals with context windows for quality scoring
    signal_evidence = []
    for sig in buyer_signals:
        idx = lower.find(sig)
        if idx != -1:
            window = text[max(0, idx - 40):idx + 60].strip().replace("\n", " ")
            signal_evidence.append(f"[{sig}] ...{window}...")

    # Penalize if signal appears in rejected context
    reject_context = any(r in lower for r in ["looking for investment", "portfolio company", "analyst at"])
    if reject_context:
        signal_evidence = [e for e in signal_evidence if not any(r in e.lower() for r in ["investment", "portfolio", "analyst"])]

    raw_score = len(signal_evidence)
    # Normalize: 0 signals = 0.0, 1 = 0.4, 3+ = 0.8, 6+ = 1.0
    score = min(1.0, raw_score * 0.15 + (0.25 if raw_score >= 1 else 0.0))
    if raw_score >= 6:
        score = 1.0
    elif raw_score >= 3:
        score = 0.8

    return ReasoningScore(
        dimension="signals",
        score=score,
        evidence=signal_evidence[:10],  # cap evidence list
        matched=score >= 0.4,
    )


def _score_company_size(text: str, icp: ICPConfig) -> ReasoningScore:
    """
    Detect company size from text mentions. Score against ICP range.
    """
    lower = text.lower()
    evidence = []

    # Funding stage → approximate headcount
    funding_map = {
        "pre-seed": (1, 10), "pre-seed": (1, 10),
        "seed": (2, 15), "series a": (10, 50),
        "series b": (50, 150), "series c": (150, 500),
        "series d": (300, 1000), "series e": (500, 2000),
        "ipo": (1000, 999999),
        "y combinator": (5, 30), "ycombinator": (5, 30),
        "ycombinator alumni": (5, 30),
        "accelerator": (2, 30),
    }
    for kw, (lo, hi) in funding_map.items():
        if kw in lower:
            evidence.append(f"{kw} (~{lo}-{hi} employees)")
            # Score against ICP range
            if lo >= icp.company_size_min and hi <= icp.company_size_max:
                return ReasoningScore(dimension="company_size", score=1.0, evidence=evidence, matched=True)
            elif hi < icp.company_size_min:
                return ReasoningScore(dimension="company_size", score=0.2, evidence=evidence, matched=False)
            else:
                return ReasoningScore(dimension="company_size", score=0.3, evidence=evidence, matched=False)

    # Explicit headcount mentions
    size_match = re.search(r"(\d+)\s*(?:-\s*\d+)?\s*(?:employee|people|staff|team size)", lower)
    if size_match:
        size = int(size_match.group(1))
        evidence.append(f"~{size} employees")
        if icp.company_size_min <= size <= icp.company_size_max:
            return ReasoningScore(dimension="company_size", score=1.0, evidence=evidence, matched=True)
        elif size < icp.company_size_min:
            return ReasoningScore(dimension="company_size", score=0.2, evidence=evidence, matched=False)
        else:
            return ReasoningScore(dimension="company_size", score=0.3, evidence=evidence, matched=False)

    return ReasoningScore(dimension="company_size", score=0.5, evidence=evidence, matched=False)


def _score_country(text: str, icp: ICPConfig) -> ReasoningScore:
    """Match country based on profile text, bio location, or post content."""
    lower = text.lower()
    evidence = []
    matched = False

    for country in icp.countries:
        if country and country.lower() in lower:
            evidence.append(country)
            matched = True

    score = 1.0 if matched else (0.5 if icp.countries else 0.5)
    return ReasoningScore(
        dimension="country",
        score=score,
        evidence=evidence,
        matched=matched,
    )


# ── Layer 2 aggregation ────────────────────────────────────────────────────────

def _aggregate_reasoning(scores: list[ReasoningScore], icp: ICPConfig) -> tuple[float, float, str]:
    """
    Combine dimension scores into a final reasoning score and confidence.
    Returns (reasoning_score, confidence, summary).
    Confidence reflects how certain the reasoning layer is.
    """
    if not scores:
        return 0.0, 0.5, "No data available to evaluate."

    # Weighted importance per dimension
    weights = {
        "title":    0.20,
        "industry": 0.30,
        "signals":  0.30,
        "country":  0.10,
        "company_size": 0.10,
    }

    total_weight = 0.0
    weighted_sum = 0.0
    dimensions_evaluated = 0

    for sc in scores:
        w = weights.get(sc.dimension, 0.1)
        weighted_sum += sc.score * w
        total_weight += w
        dimensions_evaluated += 1

    reasoning_score = weighted_sum / total_weight if total_weight else 0.0

    # Confidence: how much data we had and how strongly it agrees
    dimensions_covered = dimensions_evaluated
    avg_score = sum(s.score for s in scores) / len(scores) if scores else 0.0
    score_variance = sum((s.score - avg_score) ** 2 for s in scores) / len(scores) if scores else 0.0
    agreement = 1.0 - min(1.0, (score_variance ** 0.5))

    # ICP data richness: more ICP dimensions configured = higher baseline confidence
    icp_populated = sum(1 for v in [
        icp.industries, icp.include_title_keywords, icp.countries,
        icp.company_size_min > 0,
    ] if v)
    # 4 ICP fields populated = +0.30 boost; fewer = proportionally less
    icp_boost = icp_populated / 4.0 * 0.30  # up to +0.30 boost

    # Blend: agreement (cross-dimension coherence), signal strength (avg score),
    # coverage, and ICP data richness. Target: 0.9 for a well-scored profile with full ICP.
    confidence = min(1.0, round(
        0.20 * agreement
        + 0.45 * avg_score
        + 0.10 * (dimensions_covered / 5.0)
        + icp_boost,
        2,
    ))

    summary = f"Dimensions evaluated: {dimensions_covered}/5. Avg score: {avg_score:.2f}. Confidence: {confidence:.2f}"
    return reasoning_score, confidence, summary


# ── Layer 3: LLM fallback ──────────────────────────────────────────────────────

def _llm_filter(text: str, icp: ICPConfig, llm: LLMProvider,
                 fallback_score: float = 0.0, fallback_reasoning: str = "") -> FilterResult:
    """
    Layer 3 — LLM reasoning. Called only when Layer 2 confidence < 0.9.
    If LLM is unreachable or fails, falls back to the Layer 2 result
    rather than returning a degraded result.
    """
    system_prompt = f"""You are an expert B2B outbound sales ICP filter.
You receive ALL collected intelligence about a prospect. Evaluate it against the ICP rules below.

ICP Rules:
- Industries: {', '.join(icp.industries) or 'Any'}
- Exclude industries: {', '.join(icp.exclude_industries) or 'None'}
- Company size: {icp.company_size_min}-{icp.company_size_max} employees
- Countries: {', '.join(icp.countries) or 'Any'}
- Exclude countries: {', '.join(icp.exclude_countries) or 'None'}
- Title keywords: {', '.join(icp.include_title_keywords) or 'Any'}
- Exclude titles: {', '.join(icp.exclude_title_keywords) or 'None'}
- Exclude companies: {', '.join(icp.exclude_companies) or 'None'}

Evaluate holistically. Look for signals that match AND blockers that violate.
Return ONLY valid JSON: {{"pass": true/false, "reasoning": "...", "signals": [], "blockers": [], "score": 0.0-1.0}}"""

    user_prompt = f"Prospect data:\n{text[:8000]}\n\nRespond with JSON only."

    try:
        response = llm.complete(user_prompt, system=system_prompt)
        return _parse_llm_response(response)
    except Exception as e:
        log = __import__("logging").getLogger("vquil")
        log.warning("[FILTER] LLM call failed (%s) — using Layer 2 result as fallback", e)
        # LLM unreachable: trust the reasoning layer result
        return FilterResult(
            passed=(fallback_score >= 0.6),
            reasoning=f"[LLM unreachable, Layer 2 used] {fallback_reasoning}",
            signals=[],
            blockers=["LLM layer unavailable — scored by formulas only"],
            score=fallback_score,
            confidence=0.5,   # lower confidence since LLM didn't confirm
            layer_reached="llm_fallback",
        )


def _parse_llm_response(response: str) -> FilterResult:
    import json, re
    match = re.search(r"\{.*\}", response, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            return FilterResult(
                passed=data.get("pass", False),
                reasoning=data.get("reasoning", ""),
                signals=data.get("signals", []),
                blockers=data.get("blockers", []),
                score=float(data.get("score", 0.0)),
                confidence=0.9,
                layer_reached="llm",
            )
        except Exception:
            pass
    return FilterResult(passed=False, confidence=0.0, layer_reached="llm",
                        reasoning=response[:300], signals=[], blockers=[])


# ── Main Filter ────────────────────────────────────────────────────────────────

class FilterEngine:
    """
    Layered ICP filter:
      Layer 1 — Hard rules (exact matches, immediate pass/fail)
      Layer 2 — Reasoning formulas (fuzzy scoring across dimensions)
      Layer 3 — LLM call (only if Layer 2 confidence < 0.9)
    """

    CONFIDENCE_THRESHOLD = 0.9

    def __init__(self, llm_provider: LLMProvider | None = None):
        self.llm = llm_provider or get_llm_provider()

    def filter(self, all_text: str, icp: ICPConfig) -> FilterResult:
        """
        Evaluate a prospect's collected text against the ICP.
        Returns FilterResult with pass/fail, reasoning, signals, blockers, score, confidence.
        """
        # ── Layer 1: Hard Rules ────────────────────────────────────────────────
        hard = _apply_hard_rules(all_text, icp)

        # ── Layer 2: Reasoning Formulas — always runs, even if Layer 1 blocked ───
        dim_scores: list[ReasoningScore] = [
            _score_title(all_text, icp),
            _score_industry(all_text, icp),
            _score_signals(all_text),
            _score_company_size(all_text, icp),
            _score_country(all_text, icp),
        ]

        reasoning_score, confidence, summary = _aggregate_reasoning(dim_scores, icp)

        # Collect signals and blockers from reasoning scores
        signals = []
        blockers = []
        for sc in dim_scores:
            if sc.matched:
                signals.extend(sc.evidence)
            elif sc.dimension in ("industry", "title") and sc.score < 0.3:
                blockers.append(f"No match on {sc.dimension}")

        if hard:
            # Hard rule blocked the profile — still show Layer 2 reasoning
            return FilterResult(
                passed=False,
                reasoning=f"[Hard rule] {hard.reason} | [Reasoning layer] {summary} | Score={reasoning_score:.2f}",
                signals=signals[:10],
                blockers=[hard.blocker] + blockers,
                score=reasoning_score,
                confidence=1.0,
                layer_reached="hard_rules",
            )

        # Layer 1 passed — use Layer 2/3 result
        passed = reasoning_score >= 0.6

        if confidence >= self.CONFIDENCE_THRESHOLD - 1e-9:
            return FilterResult(
                passed=passed,
                reasoning=f"[Reasoning layer] {summary} | Score={reasoning_score:.2f}",
                signals=signals[:10],
                blockers=blockers,
                score=reasoning_score,
                confidence=confidence,
                layer_reached="reasoning",
            )

        # ── Layer 3: LLM fallback ─────────────────────────────────────────────
        log = __import__("logging").getLogger("vquil")
        log.info("[FILTER] Low confidence (%.2f < %.2f) — escalating to LLM",
                  confidence, self.CONFIDENCE_THRESHOLD)
        llm_result = _llm_filter(
            all_text, icp, self.llm,
            fallback_score=reasoning_score,
            fallback_reasoning=summary,
        )
        return llm_result
