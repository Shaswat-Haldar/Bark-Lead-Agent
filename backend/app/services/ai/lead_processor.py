from __future__ import annotations

import logging

from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from openai import OpenAIError
from sqlalchemy import select

from app.db.models import Lead
from app.db.session import SessionLocal
from app.services.ai.client import get_chat_model
from app.services.ai.prompts import (
    IDEAL_CUSTOMER_PROFILE,
    PROPOSAL_SYSTEM_INSTRUCTIONS,
    SCORING_SYSTEM_INSTRUCTIONS,
)
from app.services.ai.schemas import LeadScore

logger = logging.getLogger(__name__)


def _lead_as_text(lead: Lead) -> str:
    return (
        f"Title: {lead.title}\n"
        f"Description: {lead.description}\n"
        f"Budget: {lead.budget}\n"
        f"Location: {lead.location}\n"
    )


async def process_all_unscored_leads() -> int:
    """
    Loads leads without a score, scores them, and generates proposal if score > 0.8.
    """
    async with SessionLocal() as session:
        res = await session.execute(select(Lead).where(Lead.score.is_(None)).order_by(Lead.created_at.desc()))
        leads = res.scalars().all()

        if not leads:
            return 0

        scorer = None
        proposer = None
        try:
            llm = get_chat_model()
            scorer = _build_scorer(llm)
            proposer = _build_proposer(llm)
        except Exception as exc:
            logger.warning("LLM init failed, falling back to heuristic scoring: %s", exc)

        processed = 0
        for lead in leads:
            try:
                if scorer is not None:
                    score_obj = await scorer.ainvoke({"lead_text": _lead_as_text(lead)})
                    lead.score = float(score_obj.score)
                    lead.score_reason = score_obj.reason.strip()[:2000]
                else:
                    score, reason = _heuristic_score(lead)
                    lead.score = score
                    lead.score_reason = reason
            except OpenAIError as exc:
                logger.warning("OpenAI scoring failed for lead %s: %s", lead.id, exc)
                score, reason = _heuristic_score(lead)
                lead.score = score
                lead.score_reason = f"{reason} (LLM unavailable: {type(exc).__name__})"
            except Exception as exc:
                logger.warning("Unexpected scoring error for lead %s: %s", lead.id, exc)
                score, reason = _heuristic_score(lead)
                lead.score = score
                lead.score_reason = f"{reason} (fallback used)"

            if lead.score > 0.8 and proposer is not None:
                try:
                    proposal = await proposer.ainvoke({"lead_text": _lead_as_text(lead)})
                    lead.proposal_text = proposal.strip()
                except OpenAIError as exc:
                    logger.warning("OpenAI proposal failed for lead %s: %s", lead.id, exc)
                    lead.proposal_text = _heuristic_proposal(lead)
                except Exception as exc:
                    logger.warning("Unexpected proposal error for lead %s: %s", lead.id, exc)
                    lead.proposal_text = _heuristic_proposal(lead)
            elif lead.score > 0.8:
                lead.proposal_text = _heuristic_proposal(lead)

            processed += 1

        await session.commit()
        return processed


def _build_scorer(llm):
    # Force strict schema by using structured output.
    structured = llm.with_structured_output(LeadScore, method="json_schema")

    prompt = ChatPromptTemplate.from_messages(
        [
            SystemMessage(content=IDEAL_CUSTOMER_PROFILE + "\n\n" + SCORING_SYSTEM_INSTRUCTIONS),
            ("human", "Evaluate this lead:\n\n{lead_text}"),
        ]
    )
    return prompt | structured


def _build_proposer(llm):
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", PROPOSAL_SYSTEM_INSTRUCTIONS),
            (
                "human",
                "Write a proposal for this Bark request:\n\n{lead_text}\n\n"
                "Return only the proposal text.",
            ),
        ]
    )
    return prompt | llm


def _heuristic_score(lead: Lead) -> tuple[float, str]:
    """
    Local fallback scoring when OpenAI is unavailable (e.g., quota errors).
    """
    text = f"{lead.title} {lead.description} {lead.budget}".lower()
    score = 0.25

    if any(k in text for k in ("web app", "website", "web development", "ecommerce", "redesign")):
        score += 0.30
    if any(k in text for k in ("£5,000", "$5,000", "2000", "2,000", "budget flexible", "8000", "8,000")):
        score += 0.30
    if any(k in text for k in ("integration", "timeline", "agency", "dashboard", "serious", "experience")):
        score += 0.15

    score = max(0.0, min(1.0, score))
    return score, "Heuristic fallback score (OpenAI unavailable)."


def _heuristic_proposal(lead: Lead) -> str:
    """
    Local fallback proposal when OpenAI is unavailable.
    """
    return (
        f"Hi, thanks for sharing your project for {lead.title.lower()}. "
        f"I can see you're based in {lead.location or 'your area'} and working with a budget of {lead.budget or 'a defined range'}, "
        "which is the right setup for a quality build.\n\n"
        "I build high-conversion web solutions end-to-end (UX, frontend, backend, deployment), and I can tailor the scope around your "
        "requirements in the description to keep delivery practical and business-focused.\n\n"
        "If you'd like, I can send a short implementation plan with timeline, milestones, and a fixed estimate so you can decide quickly."
    )

