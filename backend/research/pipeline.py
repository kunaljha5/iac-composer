"""Orchestrates a research job: search -> embed/store -> summarize.

Runs in the background (FastAPI BackgroundTasks). Opens its own DB session because it
executes after the request's session is closed. Updates the ResearchJob row as it goes.
"""
import logging

from backend.config import settings
from backend.database import SessionLocal
from backend.models import ResearchJob
from backend.research import embeddings, llm, search

logger = logging.getLogger(__name__)

_QUERY_SYSTEM = (
    "You generate focused web search queries to find the latest official AWS "
    "documentation and AWS blog posts about a topic. Return one query per line, "
    "no numbering or extra text."
)


def _build_queries(topic: str) -> list[str]:
    """Use the LLM to expand the topic into AWS-focused queries; fall back to defaults."""
    defaults = [
        f"AWS {topic} documentation",
        f"{topic} site:docs.aws.amazon.com",
        f"{topic} AWS blog announcement",
    ]
    if not llm.is_configured():
        return defaults
    try:
        raw = llm.complete(
            f"Topic: {topic}\nGenerate 3-4 search queries.",
            system=_QUERY_SYSTEM,
            max_tokens=256,
        )
        queries = [line.strip("-• ").strip() for line in raw.splitlines() if line.strip()]
        return queries or defaults
    except Exception as exc:  # noqa: BLE001 - LLM is optional; degrade gracefully
        logger.warning("Query expansion failed, using defaults: %s", exc)
        return defaults


def _summarize(topic: str, docs: list[dict]) -> str | None:
    """Summarize gathered content via the LLM, if available."""
    if not llm.is_configured() or not docs:
        return None
    corpus = "\n\n".join(
        f"Source: {d['url']}\n{d['content'][:2000]}" for d in docs if d.get("content")
    )[:24000]
    try:
        return llm.complete(
            f"Summarize the key facts about '{topic}' for an engineer who will write "
            f"Infrastructure-as-Code for it. Be concise and cite source URLs.\n\n{corpus}",
            system="You are a precise AWS solutions architect.",
            max_tokens=1024,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Summary generation failed: %s", exc)
        return None


def run_research_job(job_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.get(ResearchJob, job_id)
        if job is None:
            return
        job.status = "running"
        db.commit()

        if not search.is_configured():
            raise RuntimeError(
                "DuckDuckGo search backend (ddgs) is not installed; cannot run web research."
            )

        topic = job.topic
        queries = _build_queries(topic)

        docs: list[dict] = []
        seen: set[str] = set()
        for query in queries:
            for result in search.search_and_scrape(query, settings.research_max_results):
                url = result["url"]
                if url in seen or not result.get("content"):
                    continue
                seen.add(url)
                docs.append(result)

        num_chunks = embeddings.add_documents(job.project_id, docs)
        summary = _summarize(topic, docs)

        job.num_sources = len(docs)
        job.num_chunks = num_chunks
        job.sources = [d["url"] for d in docs]
        job.summary = summary
        job.status = "completed"
        db.commit()
    except Exception as exc:  # noqa: BLE001 - record failure on the job, don't crash worker
        logger.exception("Research job %s failed", job_id)
        db.rollback()
        job = db.get(ResearchJob, job_id)
        if job is not None:
            job.status = "failed"
            job.error = str(exc)[:2000]
            db.commit()
    finally:
        db.close()
