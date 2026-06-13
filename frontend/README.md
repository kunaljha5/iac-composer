# Frontend — IaC Composer UI

A **Streamlit** single-page app for creating projects, editing their settings, installing
IaC style-guide skills, and submitting build context that triggers backend research.

See the [root README](../README.md) for the bigger picture and the [backend
README](../backend/README.md) for the API it talks to.

## Run

```bash
uv run streamlit run frontend/app.py          # http://localhost:8501
```

The backend must already be running. On load the app calls `api.health()`; if the backend
is unreachable it shows an error and stops. Override the backend URL with `IAC_API_URL`
(default `http://127.0.0.1:8000`).

## Layout

- **`app.py`** — the entire UI as a top-to-bottom Streamlit script: sidebar project
  creation, project selector, read-only details, an edit form, the skills panel, and the
  build-context intake that starts research and polls job status.
- **`api_client.py`** — a thin httpx wrapper around the backend. **Every backend call goes
  through a function here**; the UI never builds URLs or holds DB state of its own.

## Things to know

- **No package import.** Streamlit runs `app.py` as a script, so `frontend/` is on
  `sys.path` and `api_client` is imported directly (`import api_client as api`), not as
  `frontend.api_client`. Keep that import style.
- **Provider-driven IaC options.** The cloud-provider selectbox lives *outside* the create
  form so the IaC-tooling choices can react to it (`available_iac_tools`): GCP/Azure offer
  only Terraform; AWS offers all three. The edit form deliberately offers all tools so an
  existing selection is never hidden.
- **Long-running calls.** Skill installation shells out to `npx skills add` on the backend
  and can take minutes, so `api_client.install_project_skills` uses a long per-request
  timeout (the global httpx client timeout is short). Match that pattern for any other
  slow endpoint.
- **Controlled intake.** The build-context section is a one-way capture, not a chat editor:
  the user describes what to build, it's saved as project context, and a research job is
  started. Status is shown by polling the backend, not via websockets.
