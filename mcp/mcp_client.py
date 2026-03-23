"""
MCP Client - thin async wrapper around the MCP Python SDK.
Adapted from Anthropic's reference implementation for notebook-friendly usage.
"""

import json
from typing import Optional, Any
from contextlib import AsyncExitStack
from pydantic import AnyUrl
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client


class MCPClient:
    def __init__(self, command: str, args: list[str], env: Optional[dict] = None):
        self._command = command
        self._args = args
        self._env = env
        self._session: Optional[ClientSession] = None
        self._exit_stack: AsyncExitStack = AsyncExitStack()

    async def connect(self):
        server_params = StdioServerParameters(
            command=self._command,
            args=self._args,
            env=self._env,
        )
        stdio_transport = await self._exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        _stdio, _write = stdio_transport
        self._session = await self._exit_stack.enter_async_context(
            ClientSession(_stdio, _write)
        )
        await self._session.initialize()

    @property
    def session(self) -> ClientSession:
        if self._session is None:
            raise ConnectionError("Not connected. Call connect() first.")
        return self._session

    async def list_tools(self) -> list[types.Tool]:
        return (await self.session.list_tools()).tools

    async def call_tool(self, tool_name: str, tool_input: dict) -> str:
        """Call a tool and return the text result. Raises on error results."""
        result = await self.session.call_tool(tool_name, tool_input)
        texts = [c.text for c in result.content if isinstance(c, types.TextContent)]
        text = "\n".join(texts)
        if result.isError:
            raise RuntimeError(text)
        return text

    async def list_resources(self) -> list[types.Resource]:
        return (await self.session.list_resources()).resources

    async def read_resource(self, uri: str) -> Any:
        result = await self.session.read_resource(AnyUrl(uri))
        resource = result.contents[0]
        if isinstance(resource, types.TextResourceContents):
            if resource.mimeType == "application/json":
                return json.loads(resource.text)
            return resource.text

    async def list_prompts(self) -> list[types.Prompt]:
        return (await self.session.list_prompts()).prompts

    async def get_prompt(self, prompt_name: str, args: dict[str, str]) -> list:
        return (await self.session.get_prompt(prompt_name, args)).messages

    async def cleanup(self):
        try:
            await self._exit_stack.aclose()
        except BaseException as e:
            # anyio raises a RuntimeError ("Attempted to exit cancel scope in a different
            # task than it was entered in"), sometimes wrapped in a BaseExceptionGroup,
            # when tearing down a stdio_client from a Jupyter notebook cell.
            # The MCP subprocess is already terminated at this point — safe to suppress.
            _is_scope_err = lambda ex: isinstance(ex, RuntimeError) and "cancel scope" in str(ex)
            is_jupyter_teardown = _is_scope_err(e) or (
                isinstance(e, BaseExceptionGroup)
                and all(_is_scope_err(sub) for sub in e.exceptions)
            )
            if not is_jupyter_teardown:
                raise
        finally:
            self._session = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()
