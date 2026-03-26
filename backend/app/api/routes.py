from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas import LeadOut, TaskStatusOut, TriggerResponse
from app.db.models import Lead
from app.db.session import get_db
from app.worker.tasks import process_leads_task, scrape_leads_task
from app.worker.celery_app import celery_app

router = APIRouter()


@router.post("/scrape-leads", response_model=TriggerResponse)
def scrape_leads() -> TriggerResponse:
    task = scrape_leads_task.delay()
    return TriggerResponse(task_id=task.id)


@router.post("/process-leads", response_model=TriggerResponse)
def process_leads() -> TriggerResponse:
    task = process_leads_task.delay()
    return TriggerResponse(task_id=task.id)


@router.get("/leads", response_model=list[LeadOut])
async def list_leads(db: AsyncSession = Depends(get_db)) -> list[LeadOut]:
    res = await db.execute(select(Lead).order_by(Lead.created_at.desc()))
    leads = res.scalars().all()
    return [
        LeadOut(
            id=l.id,
            title=l.title,
            description=l.description,
            budget=l.budget,
            location=l.location,
            score=l.score,
            score_reason=l.score_reason,
            proposal_text=l.proposal_text,
            created_at=l.created_at,
            updated_at=l.updated_at,
        )
        for l in leads
    ]


@router.get("/tasks/{task_id}", response_model=TaskStatusOut)
def get_task_status(task_id: str) -> TaskStatusOut:
    res = celery_app.AsyncResult(task_id)
    state = res.state

    result: str | None = None
    error: str | None = None
    if res.successful():
        result = str(res.result)
    elif res.failed():
        error = str(res.result)
    else:
        # pending/started/retry/success not yet done
        if res.result is not None:
            # result may be exception or partial data
            if isinstance(res.result, BaseException):
                error = str(res.result)
            else:
                result = str(res.result)

    return TaskStatusOut(task_id=task_id, state=state, result=result, error=error)

