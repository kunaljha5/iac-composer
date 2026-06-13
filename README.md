# IaC Composer

A **Streamlit** frontend that talks over HTTP to a **FastAPI** backend, which persists
projects and a controlled "build context" intake into a local **SQLite** database.

Submitting build context triggers a background **research agent**: it searches the web
(keyless, via DuckDuckGo) and scrapes the latest AWS docs/blogs on the topic, embeds the content locally
(sentence-transformers) into a per-project **Chroma** knowledge base, and writes a
summary (via AWS Bedrock Nova Lite). The embeddings are reusable for future reference.

## Architecture

```
Streamlit (frontend/)  ──HTTP──▶  FastAPI (backend/)  ──▶  SQLite (iac_composer.db)
                                          │
                            background research pipeline
                                          │
     DuckDuckGo search + scrape ─▶ chunk ─▶ sentence-transformers ─▶ Chroma
                                          └────────────▶ Bedrock Nova Lite (summary)
```

The frontend never touches the database directly — all access goes through the API.
The chat is a controlled intake (build context only) — not a free-form message editor.

## Prerequisites

- [uv](https://docs.astral.sh/uv/)
- Python 3.12 (uv will manage it)

## Setup

```bash
uv sync
```

## Running

Run the backend and frontend in two separate terminals.

**Terminal A — backend (FastAPI):**

```bash
uv run uvicorn backend.main:app --reload
```

- API: http://127.0.0.1:8000
- Interactive docs: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

**Terminal B — frontend (Streamlit):**

```bash
uv run streamlit run frontend/app.py
```

The Streamlit app opens at http://localhost:8501.

## Configuration

| Variable               | Default                      | Description                          |
| ---------------------- | ---------------------------- | ------------------------------------ |
| `IAC_DATABASE_URL`     | `sqlite:///<root>/iac_composer.db` | Backend database URL.          |
| `IAC_API_URL`          | `http://127.0.0.1:8000`      | Backend base URL used by the frontend. |
| `IAC_LLM_PROVIDER`     | `bedrock`                    | Research-agent LLM provider.         |
| `IAC_BEDROCK_MODEL_ID` | `amazon.nova-lite-v1:0`      | Bedrock model id for the agent.      |
| `IAC_BEDROCK_REGION`   | `us-east-1`                  | AWS region for Bedrock.              |
| `IAC_EMBEDDING_MODEL`  | `all-MiniLM-L6-v2`           | Local sentence-transformers model.   |
| `IAC_CHROMA_DIR`       | `<root>/chroma_store`        | On-disk Chroma vector store path.    |
| `IAC_RESEARCH_MAX_RESULTS` | `5`                      | Search results fetched per query.    |

The SQLite file `iac_composer.db` is created in the project root on first backend startup.

> **Research prerequisites:** web search/scrape is keyless (DuckDuckGo), so no retrieval
> API key is needed. For summaries and query expansion, provide AWS credentials (standard
> chain: env vars / `~/.aws` / instance role) with Bedrock access to the model. Without
> Bedrock, the agent skips query-expansion and summaries but still searches, scrapes, and
> builds embeddings. The first research run downloads the embedding model (~80 MB).

## API endpoints

| Method | Path                              | Description                  |
| ------ | --------------------------------- | ---------------------------- |
| GET    | `/health`                         | Health check.                |
| POST   | `/projects`                       | Create a project.            |
| GET    | `/projects`                       | List projects.               |
| GET    | `/projects/{id}`                  | Get a single project.        |
| PATCH  | `/projects/{id}`                  | Alter project details (incl. IaC tooling) after init. |
| GET    | `/projects/{id}/skills`           | Skills required by the project's IaC tooling. |
| POST   | `/projects/{id}/skills/install`   | Install those skills via `npx skills add`. |
| POST   | `/projects/{id}/messages`         | Append a build-context message. |
| GET    | `/projects/{id}/messages`         | List a project's context messages. |
| POST   | `/projects/{id}/research`         | Start a background research job for a topic. |
| GET    | `/projects/{id}/research`         | List research jobs (poll for status). |
| GET    | `/projects/{id}/research/{job_id}`| Get a single research job.   |
| POST   | `/projects/{id}/knowledge/search` | Semantic search over the project's embeddings. |

### IaC tooling → skills

Projects select IaC tooling (`cloudformation`, `cdk`, `terraform` — any combination,
editable after creation). Selecting a tool maps to a predefined agent skill that is
installed so the relevant style guides are followed during later IaC generation:

| IaC tool         | Skill                  | Install command |
| ---------------- | ---------------------- | --------------- |
| `terraform`      | `terraform-style-guide` | `npx skills add https://github.com/hashicorp/agent-skills --skill terraform-style-guide` |
| `cloudformation` | `aws-cloudformation`    | `npx skills add https://github.com/aws/agent-toolkit-for-aws --skill aws-cloudformation` |
| `cdk`            | _(none yet)_            | — |

## Project layout

```
backend/    FastAPI app, SQLAlchemy models, Pydantic schemas, routers, research pipeline
frontend/   Streamlit UI and httpx API client
```

- **[backend/README.md](backend/README.md)** — API server, data model, and the research/embeddings pipeline.
- **[frontend/README.md](frontend/README.md)** — Streamlit UI and the API client.

## Out of scope (future phases)

IaC generation, auth/owner tracking, full migrations (Alembic — schema currently evolves
via lightweight in-place `ADD COLUMN` steps), and an automated test suite.
