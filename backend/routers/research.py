"""Research + knowledge-base endpoints, nested under a project."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Project, ResearchJob
from backend.research import embeddings
from backend.research.pipeline import run_research_job
from backend.schemas import (
    KnowledgeHit,
    KnowledgeSearch,
    ResearchJobRead,
    ResearchStart,
)

router = APIRouter(prefix="/projects/{project_id}", tags=["research"])


def _get_project_or_404(project_id: int, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.post("/research", response_model=ResearchJobRead, status_code=status.HTTP_202_ACCEPTED)
def start_research(
    project_id: int,
    payload: ResearchStart,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> ResearchJob:
    """Kick off a background research job for the given topic."""
    _get_project_or_404(project_id, db)
    job = ResearchJob(project_id=project_id, topic=payload.topic.strip(), status="pending")
    db.add(job)
    db.commit()
    db.refresh(job)
    background_tasks.add_task(run_research_job, job.id)
    return job


@router.get("/research", response_model=list[ResearchJobRead])
def list_research(project_id: int, db: Session = Depends(get_db)) -> list[ResearchJob]:
    _get_project_or_404(project_id, db)
    stmt = (
        select(ResearchJob)
        .where(ResearchJob.project_id == project_id)
        .order_by(ResearchJob.created_at.desc())
    )
    return list(db.scalars(stmt))


@router.get("/research/{job_id}", response_model=ResearchJobRead)
def get_research(project_id: int, job_id: int, db: Session = Depends(get_db)) -> ResearchJob:
    job = db.get(ResearchJob, job_id)
    if job is None or job.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research job not found")
    return job


@router.post("/knowledge/search", response_model=list[KnowledgeHit])
def search_knowledge(
    project_id: int, payload: KnowledgeSearch, db: Session = Depends(get_db)
) -> list[dict]:
    """Query the project's local embeddings for relevant chunks."""
    _get_project_or_404(project_id, db)
    return embeddings.search(project_id, payload.query, payload.k)
