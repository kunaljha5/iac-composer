"""Conversation message endpoints, nested under a project."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import ConversationMessage, Project
from backend.schemas import MessageCreate, MessageRead

router = APIRouter(prefix="/projects/{project_id}/messages", tags=["messages"])


def _get_project_or_404(project_id: int, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.post("", response_model=MessageRead, status_code=status.HTTP_201_CREATED)
def create_message(
    project_id: int, payload: MessageCreate, db: Session = Depends(get_db)
) -> ConversationMessage:
    _get_project_or_404(project_id, db)
    message = ConversationMessage(project_id=project_id, **payload.model_dump())
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


@router.get("", response_model=list[MessageRead])
def list_messages(project_id: int, db: Session = Depends(get_db)) -> list[ConversationMessage]:
    _get_project_or_404(project_id, db)
    stmt = (
        select(ConversationMessage)
        .where(ConversationMessage.project_id == project_id)
        .order_by(ConversationMessage.created_at)
    )
    return list(db.scalars(stmt))