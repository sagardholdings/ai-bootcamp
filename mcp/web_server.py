"""
Financial Advisors Demo — Web Server
=====================================
Python HTTP server that:
  - Serves the UI from public/
  - Provides /api/oauth-demo to generate JWT tokens
  - Provides /api/call to proxy tool calls to the MCP server
  - Provides /api/chat for LLM-powered advisor copilot
  - Provides /api/tools and /api/status

Usage:
  python web_server.py              # starts on port 8790
  OPENAI_API_KEY=sk-... python web_server.py   # enables chat
"""

import asyncio
import json
import os
import sys
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading

# Add project root to path
PROJECT_DIR = Path(__file__).parent
sys.path.insert(0, str(PROJECT_DIR))

from oauth import generate_keypair, generate_token, verify_token, ROLE_TO_SCOPE
from mcp_client import MCPClient

PORT = int(os.environ.get("DEMO_PORT", "8790"))
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
PUBLIC_DIR = PROJECT_DIR / "public"

# ---------------------------------------------------------------------------
# Globals (set up in main)
# ---------------------------------------------------------------------------
mcp_client: MCPClient | None = None
jwks_path: Path | None = None
loop: asyncio.AbstractEventLoop | None = None


# ---------------------------------------------------------------------------
# Chat with OpenAI (tool-calling loop)
# ---------------------------------------------------------------------------
ROLE_ALLOWED_TOOLS = {
    "consumer": ["list_records", "get_record", "update_record", "retirement_projection"],
    "advisor_profile": ["list_records", "get_record", "update_record"],
    "advisor_retirement": ["list_records", "get_record", "retirement_projection"],
    "admin": ["list_records", "get_record", "update_record", "retirement_projection"],
}

TOOL_DEFINITIONS = {
    "list_records": {
        "type": "function",
        "function": {
            "name": "list_records",
            "description": "List records the signed-in role can access.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "additionalProperties": False,
            },
        },
    },
    "get_record": {
        "type": "function",
        "function": {
            "name": "get_record",
            "description": "Get a specific record by id or name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "record_id": {"type": "string"},
                    "name": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
    },
    "update_record": {
        "type": "function",
        "function": {
            "name": "update_record",
            "description": "Update permitted profile fields for a record.",
            "parameters": {
                "type": "object",
                "properties": {
                    "record_id": {"type": "string"},
                    "name": {"type": "string"},
                    "address": {"type": "string"},
                    "income": {"type": "number"},
                },
                "required": ["record_id"],
                "additionalProperties": False,
            },
        },
    },
    "retirement_projection": {
        "type": "function",
        "function": {
            "name": "retirement_projection",
            "description": "Run a retirement projection for a record.",
            "parameters": {
                "type": "object",
                "properties": {"record_id": {"type": "string"}},
                "required": ["record_id"],
                "additionalProperties": False,
            },
        },
    },
}


def _build_system_prompt(role: str, sub: str) -> str:
    scope = ROLE_TO_SCOPE.get(role, "unknown")
    role_instruction = (
        "For consumer requests, assume the signed-in consumer's own record by default."
        if role == "consumer"
        else "If a user request needs a record id, ask a clarifying question."
    )
    return " ".join(filter(None, [
        "You are a financial advisor assistant embedded in a secure record system.",
        f"Active role: {role} ({scope}).",
        f"Consumer identity: {sub}." if sub else "",
        "Use the available tools to fetch data. Do not invent records.",
        role_instruction,
        "If a consumer asks for another person's data, refuse clearly.",
        "Only use tools available for this role.",
    ]))


def _derive_record_id(sub: str) -> str | None:
    return sub.replace("consumer-", "") if sub.startswith("consumer-") else None


async def _run_chat(token: str, message: str, history: list, record_id_hint: str | None) -> dict:
    if not OPENAI_API_KEY:
        return {"error": "OpenAI API key not configured. Set OPENAI_API_KEY."}

    import httpx

    auth = verify_token(token, jwks_path)
    role, sub = auth["role"], auth["sub"]

    default_record_id = record_id_hint or _derive_record_id(sub)
    allowed = ROLE_ALLOWED_TOOLS.get(role, [])
    tools = [TOOL_DEFINITIONS[t] for t in allowed if t in TOOL_DEFINITIONS]

    messages = [{"role": "system", "content": _build_system_prompt(role, sub)}]
    for msg in history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": message})

    tool_trace = []

    async with httpx.AsyncClient(timeout=60) as http:
        for _ in range(10):  # max tool-calling rounds
            resp = await http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": OPENAI_MODEL,
                    "messages": messages,
                    "tools": tools,
                    "tool_choice": "auto",
                },
            )
            data = resp.json()
            if not resp.is_success:
                return {"error": data.get("error", {}).get("message", "OpenAI request failed")}

            choice = data["choices"][0]
            assistant_msg = choice["message"]
            messages.append(assistant_msg)

            if choice["finish_reason"] != "tool_calls":
                return {"answer": assistant_msg.get("content", ""), "toolTrace": tool_trace}

            # Execute tool calls via MCP
            for tc in assistant_msg.get("tool_calls", []):
                fn = tc["function"]
                tool_name = fn["name"]
                try:
                    tool_args = json.loads(fn["arguments"])
                except json.JSONDecodeError:
                    tool_args = {}

                # Inject token and default record_id
                tool_args["token"] = token
                if "record_id" not in tool_args and default_record_id:
                    tool_args["record_id"] = default_record_id

                tool_trace.append({"tool": tool_name, "args": {k: v for k, v in tool_args.items() if k != "token"}})

                try:
                    result = await mcp_client.call_tool(tool_name, tool_args)
                except RuntimeError as e:
                    result = str(e)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                })

    return {"answer": "(Max tool rounds reached)", "toolTrace": tool_trace}


# ---------------------------------------------------------------------------
# HTTP Handler
# ---------------------------------------------------------------------------
class DemoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # quiet

    def _send_json(self, status: int, obj):
        body = json.dumps(obj, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/status":
            self._send_json(200, {"oauthEnabled": True, "transport": "stdio", "sdk": "FastMCP (Python)"})
            return

        if parsed.path == "/api/oauth-demo":
            params = parse_qs(parsed.query)
            scope = params.get("scope", ["fa:consumer"])[0]
            sub = params.get("sub", [""])[0]
            try:
                result = generate_token(scope=scope, sub=sub)
                self._send_json(200, result)
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        if parsed.path == "/api/tools":
            try:
                future = asyncio.run_coroutine_threadsafe(mcp_client.list_tools(), loop)
                tools = future.result(timeout=10)
                self._send_json(200, [{"name": t.name, "description": t.description} for t in tools])
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        # Static files
        self._serve_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/call":
            body = json.loads(self._read_body())
            tool = body.get("tool", "")
            args = body.get("args", {})
            try:
                future = asyncio.run_coroutine_threadsafe(mcp_client.call_tool(tool, args), loop)
                result = future.result(timeout=15)
                # Wrap in MCP-like format for UI compatibility
                self._send_json(200, {"content": [{"type": "text", "text": result}]})
            except RuntimeError as e:
                self._send_json(200, {"content": [{"type": "text", "text": str(e)}], "isError": True})
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        if parsed.path == "/api/chat":
            body = json.loads(self._read_body())
            token = body.get("token", "")
            message = body.get("message", "")
            history = body.get("history", [])
            record_id = body.get("record_id", "")

            if not token or not message:
                self._send_json(400, {"error": "Missing token or message"})
                return

            try:
                future = asyncio.run_coroutine_threadsafe(
                    _run_chat(token, message, history, record_id or None), loop
                )
                result = future.result(timeout=60)
                self._send_json(200, result)
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        self._send_json(404, {"error": "Not found"})

    def _serve_static(self, url_path: str):
        if url_path == "/" or url_path == "":
            url_path = "/index.html"

        file_path = PUBLIC_DIR / url_path.lstrip("/")
        # Prevent traversal
        try:
            file_path = file_path.resolve()
            if not str(file_path).startswith(str(PUBLIC_DIR.resolve())):
                raise ValueError()
        except ValueError:
            self.send_error(403)
            return

        if not file_path.is_file():
            self.send_error(404)
            return

        ext = file_path.suffix.lower()
        content_type = {
            ".html": "text/html",
            ".css": "text/css",
            ".js": "application/javascript",
            ".json": "application/json",
            ".png": "image/png",
            ".svg": "image/svg+xml",
        }.get(ext, "application/octet-stream")

        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", len(data))
        self.end_headers()
        self.wfile.write(data)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
async def _start_mcp():
    global mcp_client
    env = {
        **os.environ,
        "MCP_OAUTH_ISSUER": "https://demo.issuer.local",
        "MCP_OAUTH_AUDIENCE": "finance-mcp",
        "MCP_OAUTH_JWKS_PATH": str(jwks_path),
    }
    mcp_client = MCPClient(
        command=sys.executable,
        args=[str(PROJECT_DIR / "mcp_server.py")],
        env=env,
    )
    await mcp_client.connect()
    tools = await mcp_client.list_tools()
    print(f"  MCP connected — {len(tools)} tools available")


def main():
    global jwks_path, loop

    print("Financial Advisors MCP Demo")
    print("=" * 40)

    # 1. Generate OAuth keypair
    jwks_path = generate_keypair(PROJECT_DIR)
    print(f"  JWKS written to {jwks_path}")

    # 2. Start async event loop in background thread for MCP
    loop = asyncio.new_event_loop()

    def run_loop():
        asyncio.set_event_loop(loop)
        loop.run_forever()

    thread = threading.Thread(target=run_loop, daemon=True)
    thread.start()

    # 3. Connect MCP client
    future = asyncio.run_coroutine_threadsafe(_start_mcp(), loop)
    future.result(timeout=15)

    # 4. Start HTTP server
    server = HTTPServer(("0.0.0.0", PORT), DemoHandler)
    print(f"\n  UI ready at http://localhost:{PORT}")
    if not OPENAI_API_KEY:
        print("  (Chat disabled — set OPENAI_API_KEY to enable)")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        future = asyncio.run_coroutine_threadsafe(mcp_client.cleanup(), loop)
        future.result(timeout=5)
        loop.call_soon_threadsafe(loop.stop)
        server.server_close()


if __name__ == "__main__":
    main()
