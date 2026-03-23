"""
Financial Advisors MCP Server — OAuth/JWT Edition
===================================================
Every tool call requires a JWT token. The server verifies tokens against a JWKS,
extracts the role from the `scope` claim, and enforces role-based access control.

Environment variables:
  MCP_OAUTH_ISSUER       — expected JWT issuer  (e.g. https://demo.issuer.local)
  MCP_OAUTH_AUDIENCE     — expected JWT audience (e.g. finance-mcp)
  MCP_OAUTH_JWKS_PATH    — path to jwks.json file
"""

import json
import os
import base64
from pathlib import Path

import jwt as pyjwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
from cryptography.hazmat.backends import default_backend

from mcp.server.fastmcp import FastMCP
from pydantic import Field
from mcp.server.fastmcp.prompts import base

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
mcp = FastMCP("FinancialAdvisors", log_level="ERROR")

# ---------------------------------------------------------------------------
# Data store
# ---------------------------------------------------------------------------
DATA_PATH = Path(__file__).parent / "data" / "records.json"

def _load_records() -> list[dict]:
    with open(DATA_PATH) as f:
        return json.load(f)

def _save_records(records: list[dict]):
    with open(DATA_PATH, "w") as f:
        json.dump(records, f, indent=2)

RECORDS: list[dict] = _load_records()

# ---------------------------------------------------------------------------
# OAuth / JWT verification
# ---------------------------------------------------------------------------
OAUTH_ISSUER = os.environ.get("MCP_OAUTH_ISSUER", "").strip()
OAUTH_AUDIENCE = os.environ.get("MCP_OAUTH_AUDIENCE", "").strip()
JWKS_PATH = os.environ.get("MCP_OAUTH_JWKS_PATH", "").strip()

_jwks_cache: dict | None = None

def _load_jwks() -> dict:
    global _jwks_cache
    if _jwks_cache is not None:
        return _jwks_cache
    if not JWKS_PATH:
        raise ValueError("MCP_OAUTH_JWKS_PATH not set — cannot verify tokens")
    with open(JWKS_PATH) as f:
        _jwks_cache = json.load(f)
    return _jwks_cache

def _base64url_decode(data: str) -> bytes:
    padding = 4 - len(data) % 4
    if padding != 4:
        data += "=" * padding
    return base64.urlsafe_b64decode(data)

def _jwk_to_rsa_public_key(jwk: dict):
    n = int.from_bytes(_base64url_decode(jwk["n"]), "big")
    e = int.from_bytes(_base64url_decode(jwk["e"]), "big")
    return RSAPublicNumbers(e, n).public_key(default_backend())

def _get_signing_key(kid: str | None):
    jwks = _load_jwks()
    keys = jwks.get("keys", [])
    key = next((k for k in keys if k.get("kid") == kid), None) if kid else (keys[0] if keys else None)
    if not key:
        raise ValueError("No matching JWKS key found")
    return _jwk_to_rsa_public_key(key)

def verify_token(token: str) -> dict:
    """Verify JWT and return {role, sub}."""
    header = pyjwt.get_unverified_header(token)
    public_key = _get_signing_key(header.get("kid"))

    kwargs = {"algorithms": ["RS256"]}
    if OAUTH_ISSUER:
        kwargs["issuer"] = OAUTH_ISSUER
    if OAUTH_AUDIENCE:
        kwargs["audience"] = OAUTH_AUDIENCE

    payload = pyjwt.decode(token, public_key, **kwargs)

    scope_value = payload.get("scope", payload.get("scp", ""))
    if isinstance(scope_value, list):
        scopes = scope_value
    elif isinstance(scope_value, str):
        scopes = [s.strip() for s in scope_value.split() if s.strip()]
    else:
        scopes = []

    role = _role_from_scopes(scopes)
    if not role:
        raise ValueError("Unauthorized: no valid role scope found")

    return {"role": role, "sub": payload.get("sub", "")}

# ---------------------------------------------------------------------------
# Role definitions
# ---------------------------------------------------------------------------
SCOPE_TO_ROLE = {
    "fa:consumer": "consumer",
    "fa:advisor_profile": "advisor_profile",
    "fa:advisor_retirement": "advisor_retirement",
    "fa:admin": "admin",
}

ROLE_RULES = {
    "consumer": {
        "read_fields": ["name", "address", "income", "net_worth", "assets_breakdown", "tfsa", "rrsp", "fhsa"],
        "write_fields": ["name", "address", "income"],
        "can_project_retirement": True,
        "own_record_only": True,
    },
    "advisor_profile": {
        "read_fields": ["name", "address", "income"],
        "write_fields": ["name", "address", "income"],
        "can_project_retirement": False,
        "own_record_only": False,
    },
    "advisor_retirement": {
        "read_fields": ["name", "income", "net_worth", "tfsa", "rrsp", "fhsa"],
        "write_fields": [],
        "can_project_retirement": True,
        "own_record_only": False,
    },
    "admin": {
        "read_fields": ["name", "address", "income", "net_worth", "assets_breakdown", "tfsa", "rrsp", "fhsa"],
        "write_fields": ["name", "address", "income"],
        "can_project_retirement": True,
        "own_record_only": False,
    },
}

def _role_from_scopes(scopes: list[str]) -> str | None:
    for scope in ["fa:admin", "fa:advisor_retirement", "fa:advisor_profile", "fa:consumer"]:
        if scope in scopes:
            return SCOPE_TO_ROLE[scope]
    return None

def _find_record(record_id: str) -> dict | None:
    return next((r for r in RECORDS if r["id"] == record_id), None)

def _find_record_by_name(name: str) -> dict | None:
    matches = [r for r in RECORDS if r["name"].lower() == name.lower()]
    return matches[0] if len(matches) == 1 else None

def _filter_fields(record: dict, allowed_fields: list[str]) -> dict:
    return {"id": record["id"], **{k: record[k] for k in allowed_fields if k in record}}

def _enforce_ownership(role: str, sub: str, record: dict):
    if ROLE_RULES[role]["own_record_only"] and record.get("owner_sub") != sub:
        raise ValueError("Forbidden: consumer can only access own record.")

# ---------------------------------------------------------------------------
# Tools — every tool requires a `token` parameter (JWT)
# ---------------------------------------------------------------------------
@mcp.tool(name="list_records", description="List accessible financial records.")
def list_records(
    token: str = Field(description="OAuth JWT token"),
    query: str = Field(default="", description="Optional search filter"),
) -> str:
    auth = verify_token(token)
    role, sub = auth["role"], auth["sub"]

    if ROLE_RULES[role]["own_record_only"]:
        records = [r for r in RECORDS if r.get("owner_sub") == sub]
    else:
        records = RECORDS

    if query:
        q = query.lower()
        records = [r for r in records if q in r["name"].lower() or q in r["id"].lower()]

    return json.dumps([{"id": r["id"], "name": r["name"]} for r in records], indent=2)


@mcp.tool(name="get_record", description="Get a financial record with role-based field filtering.")
def get_record(
    token: str = Field(description="OAuth JWT token"),
    record_id: str = Field(default="", description="Record ID (e.g. 'u1')"),
    name: str = Field(default="", description="Look up by name instead"),
) -> str:
    auth = verify_token(token)
    role, sub = auth["role"], auth["sub"]

    record = _find_record(record_id) if record_id else None
    if not record and name:
        record = _find_record_by_name(name)
    if not record:
        raise ValueError("Record not found")

    _enforce_ownership(role, sub, record)
    return json.dumps(_filter_fields(record, ROLE_RULES[role]["read_fields"]), indent=2)


@mcp.tool(name="update_record", description="Update profile fields with role-based access control.")
def update_record(
    token: str = Field(description="OAuth JWT token"),
    record_id: str = Field(description="Record ID to update"),
    name: str = Field(default="", description="New name"),
    address: str = Field(default="", description="New address"),
    income: int = Field(default=0, description="New income"),
) -> str:
    auth = verify_token(token)
    role, sub = auth["role"], auth["sub"]
    rules = ROLE_RULES[role]

    if not rules["write_fields"]:
        raise ValueError(f"Forbidden: no writable fields for role '{role}'")

    record = _find_record(record_id)
    if not record:
        raise ValueError(f"Record '{record_id}' not found")

    _enforce_ownership(role, sub, record)

    updates = {}
    if name and "name" in rules["write_fields"]:
        updates["name"] = name
    if address and "address" in rules["write_fields"]:
        updates["address"] = address
    if income > 0 and "income" in rules["write_fields"]:
        updates["income"] = income

    if not updates:
        return json.dumps({"status": "no_changes", "message": "No valid updates provided"})

    record.update(updates)
    _save_records(RECORDS)
    return json.dumps({"status": "updated", "record_id": record_id, "fields_changed": list(updates.keys())})


@mcp.tool(name="retirement_projection", description="5-year retirement projection (TFSA + RRSP + FHSA).")
def retirement_projection(
    token: str = Field(description="OAuth JWT token"),
    record_id: str = Field(description="Record ID"),
) -> str:
    auth = verify_token(token)
    role, sub = auth["role"], auth["sub"]

    if not ROLE_RULES[role]["can_project_retirement"]:
        raise ValueError(f"Forbidden: retirement planning not allowed for role '{role}'")

    record = _find_record(record_id)
    if not record:
        raise ValueError(f"Record '{record_id}' not found")

    _enforce_ownership(role, sub, record)

    total = record["tfsa"] + record["rrsp"] + record["fhsa"]
    projected = round(total * 1.35)

    return json.dumps({
        "record_id": record_id,
        "registered_total": total,
        "projected_value": projected,
        "note": "Estimate assumes moderate growth over 5 years.",
    }, indent=2)


# ---------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------
@mcp.resource("records://catalog", mime_type="application/json")
def catalog_info() -> str:
    # Resources carry no auth — so this returns only non-sensitive metadata.
    # Actual record names and financial data require a JWT via the list_records tool.
    return json.dumps({
        "record_count": len(RECORDS),
        "server": "FinancialAdvisors",
        "note": "Use the list_records tool with a valid token to access record details.",
    })

@mcp.resource("records://roles", mime_type="application/json")
def role_permissions() -> str:
    return json.dumps(ROLE_RULES, indent=2)


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
@mcp.prompt(name="client_summary", description="Generate a financial summary for a client")
def client_summary(record_id: str = Field(description="Record ID")) -> list[base.Message]:
    return [base.UserMessage(
        f"Use the get_record tool to retrieve record '{record_id}', "
        f"then write a concise financial summary of the client."
    )]

@mcp.prompt(name="portfolio_review", description="Review a client's portfolio")
def portfolio_review(record_id: str = Field(description="Record ID")) -> list[base.Message]:
    return [base.UserMessage(
        f"Use get_record for '{record_id}', then retirement_projection for the same record. "
        f"Provide a portfolio review with actionable recommendations."
    )]


if __name__ == "__main__":
    mcp.run(transport="stdio")
