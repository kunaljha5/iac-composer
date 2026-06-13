"""Pydantic request/response schemas."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# --- Projects ---------------------------------------------------------------
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    cloud_provider: str | None = None
    region: str | None = None
    environment: str | None = None
    iac_tools: list[str] = Field(default_factory=list)
    status: str = "draft"


class ProjectUpdate(BaseModel):
    """Partial update — any field may be altered after a project is initialized."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    cloud_provider: str | None = None
    region: str | None = None
    environment: str | None = None
    iac_tools: list[str] | None = None
    status: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    cloud_provider: str | None
    region: str | None
    environment: str | None
    iac_tools: list[str]
    status: str
    created_at: datetime
    updated_at: datetime


# --- Conversation messages --------------------------------------------------
class MessageCreate(BaseModel):
    role: str = Field(default="user", max_length=50)
    content: str = Field(min_length=1)


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    role: str
    content: str
    created_at: datetime


# --- Skills -----------------------------------------------------------------
class SkillInfo(BaseModel):
    iac_tool: str
    skill: str
    repo: str
    command: str
    description: str


class SkillInstallResult(BaseModel):
    iac_tool: str
    skill: str
    command: str
    success: bool
    returncode: int | None
    output: str


# --- Research ---------------------------------------------------------------
class ResearchStart(BaseModel):
    topic: str = Field(min_length=1)


class ResearchJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    topic: str
    status: str
    num_sources: int
    num_chunks: int
    summary: str | None
    sources: list[str]
    error: str | None
    created_at: datetime
    updated_at: datetime


class KnowledgeSearch(BaseModel):
    query: str = Field(min_length=1)
    k: int = Field(default=5, ge=1, le=20)


class KnowledgeHit(BaseModel):
    text: str
    url: str
    title: str
    score: float