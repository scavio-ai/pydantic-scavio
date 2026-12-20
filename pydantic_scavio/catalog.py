"""Every Scavio endpoint as Pydantic AI tools, from the tool list bundled with `scavio`.

    from pydantic_scavio import scavio_agent_tools, scavio_platform_tools

    agent = Agent('openai:gpt-5-mini', tools=scavio_agent_tools())
    agent = Agent('openai:gpt-5-mini', tools=scavio_platform_tools(['costco', 'walmart']))

Searching and reading a tool's details are free; calling a tool bills that endpoint's
credits, stated in its description. Errors come back as `{'error': ...}`.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable, Iterable
from typing import Any

from pydantic_ai.tools import Tool
from scavio import ScavioClient


def _client(api_key: str | None, client: ScavioClient | None) -> ScavioClient:
    if client is not None:
        return client
    key = api_key or os.environ.get('SCAVIO_API_KEY')
    if not key:
        raise ValueError('Scavio API key is required. Pass api_key or set SCAVIO_API_KEY.')
    return ScavioClient(api_key=key)


def scavio_tool_name(name: str) -> str:
    """Catalog name to tool name: prefixed, hyphens made underscores."""
    return 'scavio_' + name.replace('-', '_')


def _tool(
    name: str,
    description: str,
    schema: dict[str, Any],
    run: Callable[[dict[str, Any]], dict[str, Any]],
) -> Tool[Any]:
    async def call(**kwargs: Any) -> dict[str, Any]:
        args = {k: v for k, v in kwargs.items() if v is not None}
        try:
            return await asyncio.to_thread(run, args)
        except Exception as exc:  # noqa: BLE001 - the model reads the error
            return {'error': str(exc)}

    json_schema = {**schema, 'type': 'object', 'properties': schema.get('properties') or {}}
    return Tool.from_schema(call, name=name, description=description, json_schema=json_schema)


def scavio_agent_tools(api_key: str | None = None, *, client: ScavioClient | None = None) -> list[Tool[Any]]:
    """search_tools, get_tool_details and call_tool: three tools for every Scavio endpoint.

    The agent describes the data it needs, reads the inputs of the tool it picked and calls
    it. An input the API refuses returns the tool's schema and is not charged.
    """
    scavio = _client(api_key, client)

    def runner(name: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
        return lambda args: scavio.tools.run_agent_tool(name, args)

    return [
        _tool(s['name'], s['description'], s['parameters'], runner(s['name']))
        for s in scavio.tools.agent_tools('json_schema')
    ]


def scavio_platform_tools(
    platforms: str | Iterable[str],
    api_key: str | None = None,
    *,
    client: ScavioClient | None = None,
) -> list[Tool[Any]]:
    """Every endpoint of the named platforms as its own tool, e.g. `['costco', 'walmart']`.

    Names are `scavio_<platform>_<endpoint>` (`scavio_costco_gas`); descriptions state the
    credit cost and the arguments are the endpoint's own JSON Schema. Keep the list short:
    every tool's definition is sent to the model on every turn.
    """
    scavio = _client(api_key, client)
    names = [platforms] if isinstance(platforms, str) else list(platforms)

    def runner(name: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
        return lambda args: scavio.tools.call(name, args)

    return [
        _tool(scavio_tool_name(d['name']), d['description'], d['parameters'], runner(d['name']))
        for d in scavio.tools.definitions(platforms=names, format='json_schema')
    ]
