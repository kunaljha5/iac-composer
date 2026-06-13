"""Thin httpx wrapper around the IaC Composer FastAPI backend."""
import os

import httpx

# Base URL of the backend API, overridable via env var.
BASE_URL = os.getenv("IAC_API_URL", "http://127.0.0.1:8000")

_client = httpx.Client(base_url=BASE_URL, timeout=10.0)


def health() -> dict:
    resp = _client.get("/health")
    resp.raise_for_status()
    return resp.json()


def list_projects() -> list[dict]:
    resp = _client.get("/projects")
    resp.raise_for_status()
    return resp.json()


def create_project(payload: dict) -> dict:
    resp = _client.post("/projects", json=payload)
    resp.raise_for_status()
    return resp.json()


def get_project(project_id: int) -> dict:
    resp = _client.get(f"/projects/{project_id}")
    resp.raise_for_status()
    return resp.json()


def update_project(project_id: int, payload: dict) -> dict:
    resp = _client.patch(f"/projects/{project_id}", json=payload)
    resp.raise_for_status()
    return resp.json()


def get_project_skills(project_id: int) -> list[dict]:
    resp = _client.get(f"/projects/{project_id}/skills")
    resp.raise_for_status()
    return resp.json()


def install_project_skills(project_id: int) -> list[dict]:
    # `npx skills add ...` on the backend may run up to 300s (see backend/skills.py).
    # Override the default client timeout so we don't give up while it's still working.
    resp = _client.post(f"/projects/{project_id}/skills/install", timeout=310.0)
    resp.raise_for_status()
    return resp.json()


def list_messages(project_id: int) -> list[dict]:
    resp = _client.get(f"/projects/{project_id}/messages")
    resp.raise_for_status()
    return resp.json()


def create_message(project_id: int, payload: dict) -> dict:
    resp = _client.post(f"/projects/{project_id}/messages", json=payload)
    resp.raise_for_status()
    return resp.json()


# --- Research / knowledge base ---------------------------------------------
def start_research(project_id: int, topic: str) -> dict:
    resp = _client.post(f"/projects/{project_id}/research", json={"topic": topic})
    resp.raise_for_status()
    return resp.json()


def list_research(project_id: int) -> list[dict]:
    resp = _client.get(f"/projects/{project_id}/research")
    resp.raise_for_status()
    return resp.json()


def search_knowledge(project_id: int, query: str, k: int = 5) -> list[dict]:
    resp = _client.post(
        f"/projects/{project_id}/knowledge/search", json={"query": query, "k": k}
    )
    resp.raise_for_status()
    return resp.json()
