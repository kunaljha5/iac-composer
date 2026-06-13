"""Streamlit UI for IaC Composer.

Run with:  uv run streamlit run frontend/app.py
Talks to the FastAPI backend over HTTP via api_client.
"""
import httpx
import streamlit as st

# Streamlit runs this file as a script, so frontend/ is on sys.path and the
# sibling module is imported directly (not as frontend.api_client).
import api_client as api

st.set_page_config(page_title="IaC Composer", page_icon="🧱", layout="wide")
st.title("🧱 IaC Composer")

CLOUD_PROVIDERS = ["", "aws", "gcp", "azure"]
ENVIRONMENTS = ["", "dev", "staging", "prod"]
STATUSES = ["draft", "active", "archived"]
IAC_TOOLS = ["cloudformation", "cdk", "terraform"]
STATUS_ICON = {"completed": "✅", "running": "⏳", "pending": "🕓", "failed": "❌"}


def available_iac_tools(provider: str) -> list[str]:
    """IaC options offered for a given provider.

    CloudFormation and CDK are AWS-specific; Terraform is cross-cloud.
    """
    if provider in ("gcp", "azure"):
        return ["terraform"]
    return IAC_TOOLS


def idx(options: list[str], value) -> int:
    return options.index(value) if value in options else 0


# --- Backend connectivity check --------------------------------------------
try:
    api.health()
except httpx.HTTPError:
    st.error(
        f"Cannot reach the backend at {api.BASE_URL}. "
        "Start it with:  uv run uvicorn backend.main:app --reload"
    )
    st.stop()


# --- Sidebar: create a new project ------------------------------------------
with st.sidebar:
    st.header("New project")
    # Provider lives outside the form so the IaC options react to its selection.
    new_provider = st.selectbox("Cloud provider", CLOUD_PROVIDERS, key="new_provider")
    with st.form("new_project", clear_on_submit=True):
        name = st.text_input("Name")
        description = st.text_area("Description")
        region = st.text_input("Region")
        environment = st.selectbox("Environment", ENVIRONMENTS)
        iac_tools = st.multiselect(
            "IaC tooling",
            available_iac_tools(new_provider),
            help="Pick any combination. CloudFormation/CDK are AWS-oriented; "
            "Terraform works across clouds. Editable later.",
        )
        status = st.selectbox("Status", STATUSES)
        submitted = st.form_submit_button("Create project")

    if submitted:
        if not name.strip():
            st.warning("Name is required.")
        else:
            payload = {
                "name": name.strip(),
                "description": description.strip() or None,
                "cloud_provider": new_provider or None,
                "region": region.strip() or None,
                "environment": environment or None,
                "iac_tools": iac_tools,
                "status": status,
            }
            try:
                created = api.create_project(payload)
                st.success(f"Created project #{created['id']}: {created['name']}")
                st.rerun()
            except httpx.HTTPError as exc:
                st.error(f"Failed to create project: {exc}")


# --- Main: select a project -------------------------------------------------
projects = api.list_projects()

if not projects:
    st.info("No projects yet. Create one from the sidebar to get started.")
    st.stop()

labels = {p["id"]: f"#{p['id']} — {p['name']} [{p['status']}]" for p in projects}
selected_id = st.selectbox(
    "Project", options=list(labels.keys()), format_func=lambda pid: labels[pid]
)

project = next(p for p in projects if p["id"] == selected_id)

# --- Project details (read-only) -------------------------------------------
cols = st.columns(5)
cols[0].metric("Cloud", project["cloud_provider"] or "—")
cols[1].metric("Region", project["region"] or "—")
cols[2].metric("Environment", project["environment"] or "—")
cols[3].metric("Status", project["status"])
cols[4].metric("IaC tools", ", ".join(project["iac_tools"]) or "—")
if project["description"]:
    st.caption(project["description"])

# --- Edit project (alterable after initialization) --------------------------
with st.expander("Edit project"):
    with st.form("edit_project"):
        e_name = st.text_input("Name", value=project["name"])
        e_desc = st.text_area("Description", value=project["description"] or "")
        e_provider = st.selectbox(
            "Cloud provider", CLOUD_PROVIDERS, index=idx(CLOUD_PROVIDERS, project["cloud_provider"])
        )
        e_region = st.text_input("Region", value=project["region"] or "")
        e_env = st.selectbox(
            "Environment", ENVIRONMENTS, index=idx(ENVIRONMENTS, project["environment"])
        )
        # All tools offered here so an existing selection is never hidden.
        e_tools = st.multiselect("IaC tooling", IAC_TOOLS, default=project["iac_tools"])
        e_status = st.selectbox("Status", STATUSES, index=idx(STATUSES, project["status"]))
        saved = st.form_submit_button("Save changes")

    if saved:
        if not e_name.strip():
            st.warning("Name is required.")
        else:
            payload = {
                "name": e_name.strip(),
                "description": e_desc.strip() or None,
                "cloud_provider": e_provider or None,
                "region": e_region.strip() or None,
                "environment": e_env or None,
                "iac_tools": e_tools,
                "status": e_status,
            }
            try:
                api.update_project(selected_id, payload)
                st.success("Project updated.")
                st.rerun()
            except httpx.HTTPError as exc:
                st.error(f"Failed to update project: {exc}")

# --- IaC tooling skills -----------------------------------------------------
st.subheader("IaC tooling skills")
required = api.get_project_skills(selected_id)
if not required:
    st.caption(
        "No predefined skills for the selected tooling. "
        "Select Terraform or CloudFormation to enable style-guide skills."
    )
else:
    st.write("These skills are installed to enforce the relevant IaC style guides:")
    for s in required:
        st.markdown(f"- **{s['skill']}** ({s['iac_tool']}) — `{s['command']}`")
        st.caption(s["description"])
    if st.button("Install required skills"):
        with st.spinner("Installing skills…"):
            results = api.install_project_skills(selected_id)
        for r in results:
            msg = f"{r['skill']} — `{r['command']}`"
            (st.success if r["success"] else st.error)(msg)
            if r["output"]:
                st.code(r["output"])

# --- Build context intake (harness) ----------------------------------------
# Controlled intake: the user only supplies build context. No free-form roles or
# editing — the input is captured and handed to the research agent.
st.subheader("Build context")
st.caption(
    "Describe what you want to build. The input is saved as project context and "
    "triggers an AI agent that researches the latest AWS docs and blogs, then builds "
    "a local embeddings knowledge base for future reference."
)

for msg in api.list_messages(selected_id):
    with st.chat_message("user"):
        st.caption(msg["created_at"])
        st.write(msg["content"])

with st.form("intake", clear_on_submit=True):
    context = st.text_area(
        "What are you trying to build?", placeholder="e.g. AWS SageMaker Unified Studio"
    )
    go = st.form_submit_button("Submit & research")

if go:
    topic = context.strip()
    if not topic:
        st.warning("Please describe what you want to build.")
    else:
        try:
            api.create_message(selected_id, {"role": "user", "content": topic})
            job = api.start_research(selected_id, topic)
            st.success(f"Context saved. Research job #{job['id']} started.")
            st.rerun()
        except httpx.HTTPError as exc:
            st.error(f"Failed to start research: {exc}")

# --- Research jobs ----------------------------------------------------------
st.subheader("Research")
if st.button("Refresh status"):
    st.rerun()

jobs = api.list_research(selected_id)
if not jobs:
    st.caption("No research yet. Submit build context above to start.")
for job in jobs:
    icon = STATUS_ICON.get(job["status"], "•")
    with st.expander(f"{icon} #{job['id']} — {job['topic']} [{job['status']}]"):
        if job["status"] == "failed" and job["error"]:
            st.error(job["error"])
        st.write(f"Sources: {job['num_sources']} · Chunks embedded: {job['num_chunks']}")
        if job["summary"]:
            st.markdown(job["summary"])
        if job["sources"]:
            st.markdown("**Sources**")
            for url in job["sources"]:
                st.markdown(f"- {url}")

# --- Knowledge base search --------------------------------------------------
st.subheader("Knowledge base")
st.caption("Search the local embeddings built from the researched documentation.")
kb_query = st.text_input("Search", key="kb_query")
if kb_query.strip():
    try:
        hits = api.search_knowledge(selected_id, kb_query.strip())
    except httpx.HTTPError as exc:
        st.error(f"Search failed: {exc}")
        hits = []
    if not hits:
        st.caption("No matches yet — run research first to populate the knowledge base.")
    for hit in hits:
        label = hit["title"] or hit["url"]
        st.markdown(f"**{hit['score']:.2f}** · [{label}]({hit['url']})")
        text = hit["text"]
        st.write(text[:500] + ("…" if len(text) > 500 else ""))
