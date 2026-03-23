# Financial Advisors MCP Demo
> A secure MCP server built in ~100 lines of Python — with JWT auth, role-based access control, and a live AI copilot.
> Run it, break it, learn it!

Built with **FastMCP** + **PyJWT** + **OpenAI**. Designed as a hands-on demo for engineers exploring how to give LLMs controlled, auditable access to sensitive data — without trusting the model to enforce the rules.

---

## What Does It Do?

Most LLM integrations bolt access control onto the client — the model is handed data and trusted to behave. This demo does it differently.

It builds a **financial data server** where:
- Every tool call requires a cryptographically signed JWT
- The server verifies the token and applies role-based field filtering on every response
- A consumer can only ever read their own record — enforced by the `sub` claim, server-side
- An LLM calling tools inherits those restrictions automatically — it cannot bypass them

The same `get_record` tool, with the same server, returns different fields (or nothing at all) depending on the token passed. The client — including the LLM — never sees data it isn't entitled to.

---

## Architecture

```
  Notebook / UI                    MCP Server (FastMCP)
  ─────────────────                ────────────────────────────────────────────
  call_tool(token=...)  ────────►  verify JWT  →  apply RBAC  →  return data
  read_resource(...)    ────────►  return metadata 
  get_prompt(...)       ────────►  return prompt template
```

```
  User message
       │
       ▼
┌──────────────────────────────────────┐
│  LLM (GPT-4o / Advisor Copilot)      │
│  · Decides which MCP tool to call    │
│  · Receives result or denial         │
└──────────────────┬───────────────────┘
                   │  call_tool(token=JWT, ...)
                   ▼
┌──────────────────────────────────────┐
│  mcp_server.py  (FastMCP / stdio)    │
│  · Verifies RS256 JWT against JWKS   │
│  · Extracts role from scope claim    │
│  · Filters fields by role            │
│  · Enforces owner_sub for consumers  │
└──────────────────┬───────────────────┘
                   │
                   ▼
┌──────────────────────────────────────┐
│  data/records.json                   │
│  8 mock Canadian client records      │
│  TFSA · RRSP · FHSA · income · ...   │
└──────────────────────────────────────┘
```

### File Overview

| File | What it does |
|------|-------------|
| `mcp_server.py` | FastMCP server — 4 tools, 1 resource, 2 prompts, full JWT verification |
| `mcp_client.py` | Async wrapper around the MCP SDK for notebook use |
| `oauth.py` | RSA keypair generation, JWT signing, JWT verification |
| `web_server.py` | Python HTTP server — serves the UI and proxies tool calls + chat |
| `demo.ipynb` | Notebook walkthrough — building blocks, access control, LLM scenarios |
| `public/` | UI — 4-panel layout with identity panel, tool buttons, copilot chat, console |
| `data/records.json` | 8 mock client records |
| `pyproject.toml` | Dependencies (managed by uv) |

### The 4 Tools

| Tool | Roles that can call it | Notes |
|------|----------------------|-------|
| `list_records` | All | Consumers see only their own record |
| `get_record` | All | Fields filtered by role; ownership enforced for consumers |
| `update_record` | `advisor_profile`, `admin` | Write access to name / address / income |
| `retirement_projection` | `consumer`, `advisor_retirement` | 5-year TFSA + RRSP + FHSA projection |

### The 4 Roles

```
  scope: fa:consumer          →  own record only, all financial fields visible
  scope: fa:advisor_profile   →  all records, name / address / income only
  scope: fa:advisor_retire    →  all records, financial fields, projections
```

---

## Setup

### Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — fast Python package manager
- An OpenAI API key (optional — only needed for the LLM chat sections)

### 1 · Install uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2 · Create the environment and install dependencies

```bash
cd mcp
uv sync
```

That's it. `uv` reads `pyproject.toml`, creates `.venv`, and installs everything.

### 3 · Register the Jupyter kernel

```bash
uv run python -m ipykernel install --user --name financial-advisors-demo --display-name "Financial Advisors Demo"
```

### 4 · Set your OpenAI API key (for the chat sections)

```bash
export OPENAI_API_KEY="sk-..."
```

---

## Two Ways to Run the Demo

### Option A — Notebook

Open `demo.ipynb` in Jupyter and run cells top to bottom.

```bash
uv run jupyter notebook demo.ipynb
```

Select the **Financial Advisors Demo** kernel. The notebook walks through:

1. Connecting to the MCP server subprocess
2. The three building blocks — Tools, Resources, Prompts
3. Generating JWTs for each role
4. Access control in action — same tool, different tokens, different fields
5. Consumer ownership enforcement
6. Role-gated tool calls
7. GPT-4o calling MCP tools automatically — three live scenarios

The last cell exports your API key and launches the web UI.

### Option B — Web UI directly

```bash
uv run python web_server.py
```

Then open [http://localhost:8790](http://localhost:8790).

The UI has four panels:

| Panel | What it does |
|-------|-------------|
| **Identity** | Choose a role + consumer, sign in, generates a JWT |
| **Actions** | Call MCP tools manually and see the raw response |
| **Advisor Copilot** | Chat with GPT-4o — it calls MCP tools to answer, JWT enforced |
| **Execution Console** | Every tool call logged with token, arguments, and result |

---

## How the Security Model Works

### JWT on every tool call

Every tool requires a `token` parameter. The server verifies it against a JWKS (RSA public key) on every call — not just at connection time.

```python
@mcp.tool()
def get_record(token: str, record_id: str) -> str:
    auth = verify_token(token)       # raises if invalid / expired
    role, sub = auth["role"], auth["sub"]
    record = find(record_id)
    enforce_ownership(role, sub, record)
    return filter_fields(record, ROLE_RULES[role]["read_fields"])
```

### Consumer ownership

The JWT `sub` claim (`consumer-u1`) is compared to the record's `owner_sub` field on every read and write. Mismatch → denied. No client-side check involved.

### Field-level filtering

The same record returns different fields depending on the role in the token:

```
  advisor_profile    → name, address, income
  advisor_retirement → name, income, net_worth, tfsa, rrsp, fhsa
  consumer           → all fields (own record only)
```

### Resources are non-sensitive by design

Resources carry no auth — so they expose only metadata (record count, server name). All PII and financial data is behind tools.

```
  resources://catalog  →  {"record_count": 8, "server": "FinancialAdvisors"}
  list_records tool    →  names scoped by JWT role (consumers see only themselves)
  get_record tool      →  fields scoped by JWT role + ownership check
```

---

## LLM Tool Calling — What the Notebook Demonstrates

```
  Scenario 1  Sofia (consumer) asks about her own accounts
              → GPT calls list_records + get_record with her token
              → Server returns her TFSA / RRSP / FHSA
              → GPT summarises

  Scenario 2  Sofia asks to see Marcus Liu's record
              → GPT calls get_record(record_id="u2") with her token
              → Server: sub mismatch → ACCESS DENIED
              → GPT explains it cannot access another person's data

  Scenario 3  Retirement advisor asks for Elena Moretti's portfolio
              → GPT calls get_record + retirement_projection
              → Server returns financial fields + 5-year projection
              → GPT produces full analysis
```

The LLM never bypasses the access control — because the enforcement is on the server, not the model.

---

## Models Used

| Model | Used for |
|-------|---------|
| `gpt-4o-mini` | LLM tool-calling loop in notebook + Advisor Copilot chat |
| RSA-2048 / RS256 | JWT signing and verification (generated fresh each session) |

---