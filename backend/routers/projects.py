"""Project endpoints."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import skills
from backend.database import get_db
from backend.models import Project
from backend.schemas import (
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    SkillInfo,
    SkillInstallResult,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _get_project_or_404(project_id: int, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectRead])
def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return list(db.scalars(select(Project).order_by(Project.created_at.desc())))


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, db: Session = Depends(get_db)) -> Project:
    return _get_project_or_404(project_id, db)


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)
) -> Project:
    """Alter project details (including IaC tooling) after initialization."""
    project = _get_project_or_404(project_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}/skills", response_model=list[SkillInfo])
def get_project_skills(project_id: int, db: Session = Depends(get_db)) -> list[dict]:
    """Skills required by the project's selected IaC tooling."""
    project = _get_project_or_404(project_id, db)
    return skills.required_skills(project.iac_tools or [])


@router.post("/{project_id}/skills/install", response_model=list[SkillInstallResult])
def install_project_skills(project_id: int, db: Session = Depends(get_db)) -> list[dict]:
    """Install the predefined skills for the project's selected IaC tooling."""
    project = _get_project_or_404(project_id, db)
    return skills.install_skills(project.iac_tools or [])