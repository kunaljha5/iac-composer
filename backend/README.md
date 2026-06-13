# Backend — IaC Composer API

A **FastAPI** service that persists projects and their build-context intake to **SQLite**,
and runs a background **research pipeline** that searches the web, builds a per-project
vector knowledge base, and summarizes findings.

See the [root README](../README.md) for setup, the full env-var table, and the complete
API endpoint list.

## Run

```bash
uv run uvicorn backend.main:app --reload     # http://127.0.0.1:8000  (docs at /docs)
```

Tables are created on startup (`lifespan` → `init_db`); no manual migration step.

## Layout

```
main.py            FastAPI app, lifespan (init_db), router registration, /health
config.py          Settings (pydantic-settings, IAC_ env prefix / .env)
database.py        Engine, SessionLocal, get_db dependency, init_db + migrations
models.py          SQLAlchemy ORM: Project, ConversationMessage, ResearchJob
schemas.py         Pydantic request/response models
skills.py          IaC tool → agent-skill mapping + `npx skills add` installer
routers/           projects.py, messages.py, research.py
research/           the research pipeline (see below)
```

## Data model (`models.py`)

- **Project** — name, cloud provider/region/environment, `status`, and `iac_tools`
  (a JSON list, any of `cloudformation` / `cdk` / `terraform`).
- **ConversationMessage** — build-context intake rows, FK to project, cascade-deleted.
- **ResearchJob** — one background research run: `topic`, `status`
  (`pending → running → completed/failed`), `num_sources`, `num_chunks`, `summary`,
  `sources`, `error`.

### Schema migrations

There is no Alembic. `database.py::init_db` runs `create_all` and then
`_apply_lightweight_migrations`, which issues `ALTER TABLE ... ADD COLUMN` for entries in
the `_ADDED_COLUMNS` dict. **When you add a column to an existing model, also add it
there**, or existing SQLite databases won't gain the column.

## Research pipeline (`research/`)

Triggered by `POST /projects/{id}/research`, which inserts a `ResearchJob` and schedules
`run_research_job` as a FastAPI **BackgroundTask** (returns `202` immediately; the client
polls `GET .../research` for status).

```
pipeline.py   Orchestrates: expand queries → search/scrape → embed/store → summarize.
              Opens its own DB session (runs after the request session closes) and
              records failures on the job row instead of crashing the worker.
search.py     Keyless web search (DuckDuckGo / ddgs) + scrape (httpx + BeautifulSoup).
              Returns [{title, url, content}]; no API key required.
embeddings.py Chunk → sentence-transformers embed → per-project Chroma collection
              (`project_{id}`). Deterministic chunk IDs (md5(url)[:10]-{i}) so re-runs
              upsert instead of duplicating. Also powers /knowledge/search.
llm.py        AWS Bedrock (Nova Lite) via the Converse API. Used for query expansion and
              summaries.
```

### Conventions to preserve

- **Graceful degradation.** The LLM is **optional**: if `llm.is_configured()` is false or
  a call raises, the pipeline falls back (default queries, no summary) but still searches,
  scrapes, and builds embeddings. Each scraped page that fails degrades to empty content
  and is filtered out — one bad page never fails a job.
- **Lazy imports.** Heavy/optional deps (`sentence_transformers`, `chromadb`, `boto3`,
  `ddgs`) are imported inside functions, often behind `@lru_cache` for the model/client
  singleton. Keep them out of module top level so importing the backend stays cheap.

## IaC tooling → skills (`skills.py`)

Each selected IaC tool maps to a predefined agent skill installed via
`npx skills add <repo> --skill <name>`, run from the repo root into `.claude/skills`.
`cdk` has no mapped skill yet and is skipped. `install_skills` degrades gracefully if
`npx` is absent and caps each install at a 300s subprocess timeout.

## Testing locally

Point the database at a throwaway file so you never touch the real `iac_composer.db`:

```bash
IAC_DATABASE_URL="sqlite:///$(mktemp -d)/test.db" uv run uvicorn backend.main:app
```
