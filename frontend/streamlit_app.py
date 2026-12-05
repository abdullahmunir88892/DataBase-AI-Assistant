"""Run: python -m streamlit run frontend/streamlit_app.py"""
import os
import sys
from pathlib import Path

import httpx
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings

st.set_page_config(page_title="Database AI Assistant", page_icon="▤", layout="wide")

# Community Cloud root secrets become environment variables. Explicit copy also supports local secrets.
try:
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL", "APP_MODE", "BACKEND_URL"):
        if name in st.secrets:
            os.environ.setdefault(name, str(st.secrets[name]))
except FileNotFoundError:
    pass

settings = get_settings()
mode = os.getenv("APP_MODE", "api").lower()
backend = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")

st.markdown("""
<style>
.block-container {max-width: 1200px; padding-top: 2.4rem; padding-bottom: 3rem;}
h1 {letter-spacing: -1.5px; font-weight: 750 !important;}
h2, h3 {letter-spacing: -.5px;}
[data-testid="stSidebar"] {border-right: 1px solid #dce4ed;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius: 14px;}
.eyebrow {color: #087f75; font-size: 12px; font-weight: 750; letter-spacing: 2px;}
.intro {color: #617287; font-size: 17px; margin-bottom: 1.4rem;}
.chip {display: inline-block; color: #09665e; background: #e2f3ef; border: 1px solid #bfe3d9;
padding: 5px 11px; border-radius: 20px; margin-right: 7px; font-size: 12px; font-weight: 600;}
.empty {padding: 18px 4px; color: #607287; line-height: 1.7;}
.footnote {color: #718298; font-size: 12px; margin-top: 22px;}
</style>
""", unsafe_allow_html=True)


def load_workspace():
    if mode == "embedded":
        from app.database.seed import initialize_database
        from app.database.db import inspect_schema
        initialize_database(settings.database_path)
        return {"database_ready": True, "gemini_configured": settings.configured,
                "model": settings.model}, inspect_schema(settings.database_path)
    health = httpx.get(f"{backend}/health", timeout=5, trust_env=False)
    health.raise_for_status()
    schema = httpx.get(f"{backend}/database/schema", timeout=5, trust_env=False)
    schema.raise_for_status()
    return health.json(), schema.json()


def ask_question(question, history):
    if mode == "embedded":
        from app.agent.graph import DatabaseAssistant
        from app.api.schemas import AskRequest
        return DatabaseAssistant(settings).ask(AskRequest(question=question, history=history)).model_dump()
    response = httpx.post(f"{backend}/ask", json={"question": question, "history": history},
                          timeout=210, trust_env=False)
    if response.is_error:
        try:
            detail = response.json().get("detail", "The backend could not complete the request.")
        except ValueError:
            detail = "The backend could not complete the request."
        raise RuntimeError(detail if isinstance(detail, str) else "Check the question and conversation length.")
    return response.json()


if "conversation" not in st.session_state:
    st.session_state.conversation = []

workspace_error = None
try:
    health, schema = load_workspace()
except (httpx.HTTPError, OSError, ValueError):
    health, schema = {}, {"tables": []}
    workspace_error = "Backend unavailable. Start FastAPI on port 8000, then refresh this page."

with st.sidebar:
    st.markdown("### ▤  STORE INTELLIGENCE")
    st.caption("DATABASE AI ASSISTANT")
    st.divider()
    st.markdown("**Workspace**")
    st.write("Fictional online store")
    st.caption("January – March 2026 · PKR")
    if health.get("database_ready"):
        st.success("Database connected")
    else:
        st.warning("Database not connected")
    st.caption("GEMINI MODEL")
    st.code(health.get("model") or settings.model or "Not configured", language=None)
    st.caption("Credentials configured · connection checked on request" if health.get("gemini_configured")
               else "Add API credentials to the private environment configuration.")
    st.divider()
    st.markdown("**Explore the schema**")
    for table in schema["tables"]:
        with st.expander(table["name"]):
            for column in table["columns"]:
                st.text(f"{column['name']} · {column['type']}" + (" · PK" if column["primary_key"] else ""))
            for key in table["foreign_keys"]:
                st.caption(f"{key['column']} → {key['references_table']}.{key['references_column']}")
    st.divider()
    st.caption("Revenue includes completed orders only. All customer information is fictional.")
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.conversation = []
        st.rerun()

st.markdown('<div class="eyebrow">YOUR DATA, EXPLAINED</div>', unsafe_allow_html=True)
st.title("Database AI Assistant")
st.markdown('<div class="intro">Ask questions about your business data using an AI-powered SQL agent.</div>', unsafe_allow_html=True)
st.markdown('<span class="chip">Read-only access</span><span class="chip">SQL you can inspect</span><span class="chip">Fictional store data</span>', unsafe_allow_html=True)
st.write("")

if workspace_error:
    st.warning(workspace_error)

with st.container(border=True):
    st.subheader("What would you like to know?")
    st.caption("Explore sales, customers and products. Follow-up questions use your recent conversation.")
    examples = ["Which five products generated the highest revenue?",
                "Show monthly sales.", "Which products have never been ordered?"]
    columns = st.columns(3)
    for column, label, question in zip(columns, ["Top products", "Monthly sales", "Unordered products"], examples):
        if column.button(label, use_container_width=True):
            st.session_state.question = question
    with st.form("question_form"):
        question = st.text_area("Your question", key="question", max_chars=2000, height=90,
                                placeholder="e.g. Which customer placed the most orders?")
        submit = st.form_submit_button("Ask assistant →", type="primary",
                                       disabled=not health.get("database_ready", False))

if submit:
    if not question.strip():
        st.warning("Enter a question to get started.")
    else:
        history = []
        for turn in st.session_state.conversation[-6:]:
            history.extend([{"role": "user", "content": turn["question"]},
                            {"role": "assistant", "content": turn["response"]["answer"][:12000]}])
        try:
            with st.spinner("Inspecting the data and preparing your answer…"):
                result = ask_question(question.strip(), history)
            st.session_state.conversation.append({"question": question.strip(), "response": result})
            st.session_state.conversation = st.session_state.conversation[-6:]
        except httpx.TimeoutException:
            st.error("The request timed out. Check the backend and Gemini service before retrying.")
        except httpx.HTTPError:
            st.error("Could not reach the backend. Check that FastAPI is running.")
        except Exception as error:
            from app.agent.errors import AssistantError
            if isinstance(error, (AssistantError, RuntimeError)):
                st.error(str(error))
            else:
                st.error("Unable to complete this question. Check the application configuration.")

if not st.session_state.conversation:
    with st.container(border=True):
        st.markdown("### From question to evidence")
        steps = st.columns(3)
        for column, title, description in zip(steps,
                ["01 · Ask naturally", "02 · Query the store", "03 · Inspect the answer"],
                ["Start with a business question. No SQL knowledge required.",
                 "Gemini chooses database tools to retrieve actual records.",
                 "Read the explanation, open the SQL and verify the returned rows."]):
            with column:
                st.markdown(f"**{title}**")
                st.caption(description)
else:
    latest = st.session_state.conversation[-1]
    response = latest["response"]
    st.subheader("Your answer")
    st.caption(latest["question"])
    with st.container(border=True):
        st.markdown(response["answer"])
        st.caption(f"Model: {response['model']} · {len(response['tool_executions'])} tool executions")
    for index, result in enumerate(response["results"], 1):
        with st.expander(f"SQL query {index} · {result['row_count']} rows returned"):
            st.code(result["sql"], language="sql")
        if result["rows"]:
            import pandas as pd
            st.dataframe(pd.DataFrame(result["rows"], columns=result["columns"]), hide_index=True,
                         use_container_width=True)
        else:
            st.info("The query returned no matching records.")
        if result["truncated"]:
            st.warning("Showing the first 100 rows. Ask for a narrower result or an aggregate.")
    with st.expander("Tool execution details"):
        for index, trace in enumerate(response["tool_executions"], 1):
            st.write(f"{index}. **{trace['name']}** · {trace['status']} · {trace['duration_ms']} ms")
            st.caption(trace["detail"])
    if len(st.session_state.conversation) > 1:
        with st.expander("Previous questions"):
            for turn in st.session_state.conversation[:-1]:
                st.markdown(f"**{turn['question']}**")
                st.markdown(turn["response"]["answer"])

st.markdown('<div class="footnote">Database AI Assistant · Answers are generated by Gemini. Verify the SQL and result table.</div>', unsafe_allow_html=True)
