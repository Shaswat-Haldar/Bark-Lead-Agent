from __future__ import annotations


IDEAL_CUSTOMER_PROFILE = """You are evaluating Bark buyer requests for a web development agency.

Ideal customer profile:
- High-end web development (custom websites, web apps, ecommerce, redesign with strategy)
- Budget likely above $2,000 (or local equivalent)
- Serious buyer with clear requirements and intent to hire
- Signals: timeline, scope detail, decision-maker language, existing site context, number of pages/features, integrations

Bad fits:
- Tiny brochure sites, student projects, “cheap”, “lowest price”, “quick 1-page”
- Vague requests with no details and low budget
"""


SCORING_SYSTEM_INSTRUCTIONS = """Return STRICT JSON only (no markdown, no backticks, no extra keys).
Schema:
{
  "score": float,  // must be between 0.0 and 1.0 inclusive
  "reason": "short explanation"
}
"""


PROPOSAL_SYSTEM_INSTRUCTIONS = """Write a 3-paragraph proposal that sounds like a real human professional.
Hard constraints:
- MUST reference at least two specific details from the lead (e.g., budget/timeline/location/feature requirements/industry).
- Do NOT use generic AI tone, do NOT say "As an AI".
- Keep it concise and confident.
"""

