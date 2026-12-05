# Database AI Assistant

Explore store data in natural language and review every answer alongside its SQL queries and supporting database records.

Database AI Assistant combines Gemini function calling with a bounded LangGraph workflow and layered SQL safeguards. It provides a Streamlit workspace and FastAPI backend for querying customers, products, orders, and sales.

![Database AI Assistant dashboard](docs/screenshots/dashboard.png)

[Watch the application walkthrough](<database ai assistant.mp4>)

## Problem and objectives

Business users may know what they want to learn without knowing SQL. This application translates their questions into database queries, executes those queries, and explains the returned evidence. The application makes database exploration accessible while keeping queries and results visible for review. The included fictional dataset provides a repeatable starting point for installation and testing.

The LLM chooses tools and writes SQL. Python executes the tools. SQLite calculates the answer. Gemini explains the results. No keyword matching or hardcoded answers are used in the application.

## Technology

| Component | Responsibility |
|---|---|
| Python | Application and database logic; tested locally on 3.14.0 |
| Gemini Developer API | Model inference using the exact configured model |
| LangChain Google Gen AI integration | Converts Python tools to Gemini function declarations and preserves tool messages |
| LangGraph | Controls the model/tool loop and conversation state |
| SQLite | Four relational tables in `store.db` |
| SQLGlot | Parses and validates generated SQL |
| FastAPI + Pydantic | Validated HTTP requests and structured responses |
| Streamlit | Question input, answers, SQL, rows, and tool trace |
| Pytest | Offline tests with mocked model replies |
| python-dotenv | Private local configuration |

Direct dependencies are pinned in `requirements.txt` to the locally tested versions. Python 3.11+ is intended; use 3.14 to reproduce the tested environment. Other interpreter versions and Docker have not been exercised locally.

## Architecture

```mermaid
flowchart LR
    browser["Streamlit dashboard"] -->|"Question and recent history"| api["FastAPI"]
    api --> agent["One LangGraph agent"]
    agent -.->|"Messages and tool declarations"| gemini["Gemini Developer API"]
    gemini -.->|"Function calls or answer"| agent
    agent --> tools["inspect_database / execute_sql"]
    tools --> guard["SQLGlot and SQLite safeguards"]
    guard --> db[("store.db")]
```

The graph is `START → agent → conditional decision`. A response containing function calls goes to the tools node, then back to the agent. A final text response ends the graph. There are at most five tool rounds, four calls in one round, and six model invocations per question. Exceeding the budget produces a clear error.

Each request includes up to twelve recent user/assistant messages. The frontend retains six question/answer pairs in its browser session. No global conversation store or long-term memory is used. Follow-up questions use that history, but the model must query the database again for factual answers. It receives the real schema and SQL results as `ToolMessage` objects correlated with Gemini's function-call IDs.

### Two tools

- `inspect_database()` returns the four tables, columns, keys, currency, and revenue definition.
- `execute_sql(sql)` validates and executes a read-only query. It returns `sql`, `columns`, `rows`, `row_count`, and `truncated`, or a safe error the model can use to correct its next query.

Every question initially requires a genuine function call using `bind_tools(..., tool_choice="any")`. Subsequent turns allow Gemini to choose another tool or finish. Both tools are available to the same agent. LangGraph is the workflow controller; it does not generate SQL itself.

## Database

The seed has **46 fictional records**: eight customers, eight products, ten orders, and twenty order items. Dates cover January–March 2026. Email addresses use the reserved `.test` domain.

| Table | Columns | Relationships |
|---|---|---|
| Customers | customer_id (PK), name, email, city | One customer can place many orders |
| Products | product_id (PK), product_name, category, price | One product can appear in many order items |
| Orders | order_id (PK), customer_id (FK), order_date, order_status | Belongs to a customer; has many items |
| Order_Items | order_item_id (PK), order_id (FK), product_id (FK), quantity, unit_price | Links an order to a product |

Revenue means `SUM(quantity * unit_price)` for **completed** orders. Pending and cancelled orders are excluded unless explicitly requested. Prices are in **PKR**. Historical `unit_price` is intentional: an item's sale price need not equal today's product price.

The initializer uses fixed primary keys and conflict handling. Running it again adds no duplicates and does not overwrite existing records. It is a seed initializer, not a migration or reset utility.

## Local setup

Open PowerShell in this directory:

```powershell
git clone https://github.com/abdullahmunir88892/DataBase-AI-Assistant.git
cd DataBase-AI-Assistant
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For a fresh clone only, copy `.env.example` to `.env`. **Do not overwrite an existing `.env`.** Edit that private file:

```dotenv
GEMINI_API_KEY=your_private_gemini_api_key
GEMINI_MODEL=your_selected_tool_calling_model
APP_MODE=api
BACKEND_URL=http://127.0.0.1:8000
```

`GOOGLE_API_KEY` is also supported, including the existing local configuration. Set only one key variable; if both are nonempty, `GEMINI_API_KEY` wins. Existing process environment variables take precedence over `.env`. No credential values are printed by the application. There is no automatic model fallback, Vertex AI use, OpenAI API use, or billing setup.

Initialize the database:

```powershell
.\.venv\Scripts\python.exe -m app.database.seed
```

Start the backend in one terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal, from the same directory:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Open **http://127.0.0.1:8501**. API documentation is at **http://127.0.0.1:8000/docs**. Backend startup also initializes the database safely. Stop each terminal process with `Ctrl+C`.

On macOS/Linux, use `.venv/bin/python` instead of `.\.venv\Scripts\python.exe`.

## API contract

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness, database availability, model name, credential presence; no Gemini call |
| `GET /database/schema` | Table columns, foreign keys, and data conventions |
| `POST /ask` | Run the agent and return the answer, SQL results, and tool trace |

Example request:

```json
{
  "question": "How many customers are in the database?",
  "history": []
}
```

An answer contains `answer`, `model`, `sql` (the last successful SQL query, or null), `results` (all successful queries), and `tool_executions`. Each result keeps column names separate from row arrays, preserving column order. Errors use a safe `detail` message and, for agent errors, a machine-readable `code`.

`gemini_configured: true` means credentials are present; it does **not** mean connectivity or tool calling was verified. `/health` explicitly reports `gemini_connectivity: "not_checked"`.

## Tests and live verification

Local verification on **December 5, 2026**:

- **52 offline tests passed; 1 opt-in integration test skipped.** Normal test execution made no Gemini calls.
- `pip check` found no broken requirements.
- The separate live verification script successfully accessed **gemini-4-hydrogen**, observed `inspect_database` and `execute_sql`, and received the correct customer count of **8** from SQLite.
- Earlier live attempts returned Google's temporary **503 UNAVAILABLE / high demand** response. A later retry succeeded using the same model and key.
- A subsequent real dashboard request reached FastAPI but the provider timed out; the API returned 504 and the UI displayed the error. A successful live answer through the entire browser-to-API path was not confirmed in this session. Offline UI/API tests and the direct live agent verification passed independently.
- Browser automation verified dashboard rendering, example-button behavior, and the mobile viewport. Screenshots were captured from the actual app.
- A scan of public source and documentation found no copies of the configured API key.

Python 3.14 emitted dependency deprecation warnings from LangSmith and Google Gen AI; they did not fail the tests. GitHub Actions, Docker, and hosted deployment are prepared but have not been run in this environment.

Ordinary tests do not call Gemini or consume its quota:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
```

Tests cover idempotent initialization, foreign keys, schema inspection, SELECTs and CTEs, unsafe statements, multiple statements, row caps, query timeout, read-only connections, actual LangGraph execution with mocked model replies, SQL correction, follow-up context, bounded loops, provider failures, API validation, and Streamlit question/result interactions.

To verify your actual configured model, explicitly run:

```powershell
.\.venv\Scripts\python.exe scripts/verify_gemini.py
```

This checks model access, then asks Gemini to count the customers through real database tools and verifies that the result is eight. It uses API quota. It does not enable billing or switch models. Alternatively, opt into the integration test:

```powershell
$env:RUN_GEMINI_INTEGRATION = "1"
.\.venv\Scripts\python.exe -m pytest -m integration -q
Remove-Item Env:RUN_GEMINI_INTEGRATION
```

Provider responses are handled separately: authentication/access failure, unavailable model, invalid configuration, quota/rate limit (429), timeout, high demand/unavailability (503), or network/service failure. No automatic retries are configured in the LangChain model; the user can retry intentionally.

## Example questions

| Question | Seed-data reference for checking the answer |
|---|---|
| How many customers are in the database? | 8 |
| Which product has the highest price? | Mechanical Keyboard, PKR 8,500 |
| Which five products generated the highest revenue? | Keyboard 24,500; Hub 13,500; Stand 10,200; Mouse 9,900; Notebook Set 9,300 |
| Which customer placed the most orders? | Amina Farid, 3 orders |
| What is the total revenue? | PKR 78,600 for completed orders |
| Which city has the most customers? | Islamabad, 3 |
| Show monthly sales. | January 19,200; February 13,600; March 45,800 PKR |
| Which products have never been ordered? | Travel Pouch |

These are seed-data reference values, not hardcoded application responses. Gemini may phrase its answer differently. Ask a follow-up such as “Only show Islamabad customers,” then open the SQL and inspect the returned rows.

The screenshot above is captured from the running app. [Mobile screenshot](docs/screenshots/mobile.png). To recapture without making a Gemini call, start both services, install the optional development tool `playwright`, and run `python scripts/capture_dashboard.py --channel msedge` with the virtual environment's Python. Other machines can install Playwright Chromium and omit `--channel`.

The capture utility also accepts `--live` to submit a real question through the dashboard and capture its answer if successful. This optional check consumes Gemini quota and reports provider errors instead of creating a simulated answer screenshot.

## Security boundaries and limitations

- `.env`, local secrets, logs, virtual environments, and generated databases are ignored by Git and excluded from Docker's build context. Source and examples contain placeholders only.
- SQLGlot permits one SELECT or SELECT set operation, including read-only CTEs. Writes, DDL, transactions, PRAGMA, ATTACH, and multi-statement input are rejected.
- The agent connection uses SQLite URI `mode=ro` and `PRAGMA query_only=ON`. A SQLite authorizer permits reads only from the four store tables, blocks extension/file-access functions, and denies other actions.
- Results are capped at 100 rows with an explicit truncation flag. A progress handler interrupts long queries after approximately two seconds; SQL length, expression depth, and value length are limited. This is a lightweight guard, not a process-level sandbox for hostile workloads.
- Provider calls have timeouts and bounded graph iterations. Provider exception text and credential-bearing URLs are not returned to clients.
- The current release has no authentication or abuse prevention. Keep the local services bound to localhost. An unauthenticated public deployment would allow visitors to consume your Gemini quota.
- Questions, schema, and returned rows are sent to Google for inference. The supplied records are fictional. Connecting sensitive data requires appropriate access controls and a review of provider data-handling requirements.
- The LLM can still misunderstand a question or summarize a valid SQL result incorrectly. Read-only enforcement protects database integrity; it does not prove semantic correctness. Review the SQL, filters, and rows.
- Numeric SQLite prices keep this sample understandable; a financial production system should use integer minor units or an appropriate decimal design. Taxes, discounts, refunds, inventory, and profit are not modeled.
- Conversation memory lasts only for the current browser session and is bounded to six exchanges. The application does not stream tokens or persist conversations.

## Deployment preparation

Nothing is deployed automatically. First confirm the local tests and live Gemini verification.

### Streamlit Community Cloud

Community Cloud runs a Streamlit entrypoint; it does not launch this separate FastAPI process for you. The app therefore supports **embedded mode**, which uses the same agent, tools, schema, and SQLite code directly inside Streamlit.

1. Put the source in a repository after checking the ignored files. Never commit `.env` or `.streamlit/secrets.toml`.
2. Select `frontend/streamlit_app.py` as the entrypoint and a supported Python version compatible with `requirements.txt`.
3. In the app's private secrets settings, enter:

   ```toml
   GEMINI_API_KEY = "your_private_gemini_api_key"
   GEMINI_MODEL = "your_selected_tool_calling_model"
   APP_MODE = "embedded"
   ```

4. The fictional database is seeded in the app's local filesystem. Cloud restarts may recreate it; retain the seed script to restore the supplied read-only dataset after a restart.
5. Restrict access using the host's available controls and understand the API quota implications before sharing. Hosting instructions do not change your Google project's billing state.

To retain the HTTP architecture, deploy FastAPI separately with its private secrets, keep `APP_MODE="api"`, and set `BACKEND_URL` to its HTTPS URL.

### Docker backend

```powershell
docker build -t database-ai-assistant .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 database-ai-assistant
```

The image runs as a non-root user and does not contain `.env`. Run the frontend locally against it. The Dockerfile is supplied for deployment preparation; local Docker execution has not been verified.

## Folder structure

```text
database-ai-assistant/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── main.py
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── errors.py
│   │   ├── graph.py
│   │   ├── state.py
│   │   └── tools.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py
│   │   └── schemas.py
│   └── database/
│       ├── __init__.py
│       ├── db.py
│       └── seed.py
├── frontend/streamlit_app.py
├── scripts/
│   ├── verify_gemini.py
│   └── capture_dashboard.py
├── tests/
│   ├── conftest.py
│   ├── test_agent.py
│   ├── test_api.py
│   ├── test_config.py
│   ├── test_database.py
│   ├── test_frontend.py
│   ├── test_integration.py
│   ├── test_sql_security.py
│   └── test_tools.py
├── docs/screenshots/
│   ├── dashboard.png
│   └── mobile.png
├── .github/workflows/tests.yml
├── .streamlit/config.toml
├── .dockerignore
├── .env                         # private, ignored; existing configuration preserved
├── .env.example
├── .gitignore
├── Dockerfile
├── pytest.ini
├── requirements.txt
├── README.md
└── store.db                     # generated, ignored
```

Local `.venv/` and `artifacts/` hold dependencies and development logs; both are ignored.


## Official references

- [Gemini getting started](https://aistudio.google.com/docs/get-started)
- [Google Gen AI Python SDK](https://googleapis.github.io/python-genai/)
- [LangChain Gemini integration and function calling](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai)
- [LangGraph model/tool workflow](https://docs.langchain.com/oss/python/langgraph/quickstart)
- [Streamlit Community Cloud secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
