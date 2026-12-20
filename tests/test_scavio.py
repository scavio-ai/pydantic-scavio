"""Tests for the Scavio search tool."""

from __future__ import annotations

import os
import re
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from scavio import AsyncScavioClient

import pydantic_scavio
from pydantic_scavio import ScavioSearchTool, scavio_search_tool

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"
MINIMUM_SCAVIO = (0, 134, 0)

V2_RESPONSE = {
    "search_information": {"total_results": 1000},
    "organic_results": [
        {
            "position": 1,
            "title": "Pydantic AI",
            "link": "https://pydantic.dev/docs/ai/overview/",
            "snippet": "Pydantic AI is a Python agent framework.",
        },
        {
            "position": 2,
            "title": "GitHub - pydantic/pydantic-ai",
            "link": "https://github.com/pydantic/pydantic-ai",
            "snippet": "Agent framework, the Pydantic way.",
            "date": "Jan 1, 2026",
        },
    ],
    "credits_used": 1,
    "credits_remaining": 999,
}


def make_mock_client() -> MagicMock:
    client = MagicMock(spec=AsyncScavioClient)
    client.google = MagicMock()
    client.google.search = AsyncMock(return_value=V2_RESPONSE)
    return client


async def test_basic_search():
    """v2 organic_results are normalized to position/title/url/domain/content."""
    client = make_mock_client()
    tool = ScavioSearchTool(client=client)
    results = await tool("What is Pydantic AI?")
    assert results == [
        {
            "position": 1,
            "title": "Pydantic AI",
            "url": "https://pydantic.dev/docs/ai/overview/",
            "domain": "pydantic.dev",
            "content": "Pydantic AI is a Python agent framework.",
            "date": None,
        },
        {
            "position": 2,
            "title": "GitHub - pydantic/pydantic-ai",
            "url": "https://github.com/pydantic/pydantic-ai",
            "domain": "github.com",
            "content": "Agent framework, the Pydantic way.",
            "date": "Jan 1, 2026",
        },
    ]
    client.google.search.assert_awaited_once_with("What is Pydantic AI?", gl=None, hl=None)


async def test_country_and_language_translated():
    """country_code/language map to the v2 gl/hl wire params."""
    client = make_mock_client()
    tool = ScavioSearchTool(client=client)
    await tool("restaurants", country_code="fr", language="fr")
    client.google.search.assert_awaited_once_with("restaurants", gl="fr", hl="fr")


async def test_factory_with_bound_params():
    """Factory-bound params are hidden from the LLM tool schema and forwarded on call."""
    client = make_mock_client()
    tool = scavio_search_tool(client=client, country_code="us", language="en")
    schema = tool.function_schema.json_schema
    assert "query" in schema["properties"]
    assert "country_code" not in schema["properties"]
    assert "language" not in schema["properties"]


def test_factory_requires_api_key_or_client():
    with pytest.raises(ValueError, match="Either api_key or client must be provided"):
        scavio_search_tool()  # pyright: ignore[reportCallIssue]


def test_factory_with_client():
    client = AsyncScavioClient(api_key="test-key")
    tool = scavio_search_tool(client=client)
    assert tool.name == "scavio_search"


def test_surface_is_exactly_one_tool():
    """Hand-written tools for Google, HEB, Kroger and Decathlon, plus the catalog tools.

    Guards the export list against silent growth.
    """
    from pydantic_scavio import __all__ as exported

    assert set(exported) == {
        'ScavioSearchResult',
        'ScavioSearchTool',
        'scavio_search_tool',
        'scavio_heb_search_tool',
        'scavio_heb_product_tool',
        'scavio_heb_stores_tool',
        'scavio_kroger_search_tool',
        'scavio_kroger_product_tool',
        'scavio_decathlon_search_tool',
        'scavio_decathlon_product_tool',
        'scavio_agent_tools',
        'scavio_platform_tools',
        'scavio_tool_name',
    }
    tool = scavio_search_tool(client=make_mock_client())
    assert tool.name == 'scavio_search'


async def test_only_google_search_is_ever_called():
    """A client that raises on any other namespace proves nothing else is reachable."""

    class _StrictClient:
        def __init__(self):
            self.google = MagicMock()
            self.google.search = AsyncMock(return_value=V2_RESPONSE)

        def __getattr__(self, name):
            raise AssertionError(f'curated surface: {name} is not exposed by pydantic-scavio')

    results = await ScavioSearchTool(client=_StrictClient())('anything')
    assert len(results) == 2


async def test_uses_google_v2_vocabulary_only():
    """/api/v1/google is retired (410). Only the v2 params gl/hl reach the SDK."""
    client = make_mock_client()
    await ScavioSearchTool(client=client)('x', country_code='us', language='en')
    _, kwargs = client.google.search.call_args
    assert kwargs == {'gl': 'us', 'hl': 'en'}
    assert not {'country_code', 'language', 'light_request', 'search_type', 'page'} & set(kwargs)


@pytest.mark.skipif(not PYPROJECT.is_file(), reason="pyproject.toml is only present in a source checkout")
def test_version_is_declared_once_in_effect():
    """The version lives in two files; a bump that misses one ships a lying `__version__`."""
    declared = re.search(r'^version = "([^"]+)"', PYPROJECT.read_text(encoding="utf-8"), re.MULTILINE)
    assert declared is not None, "pyproject.toml must declare a version"
    assert declared.group(1) == pydantic_scavio.__version__


@pytest.mark.skipif(not PYPROJECT.is_file(), reason="pyproject.toml is only present in a source checkout")
def test_scavio_floor_is_current():
    """A stale `scavio` floor lets a resolver install an SDK without the current namespaces.

    The package then installs cleanly and fails at import time in someone else's agent.
    """
    match = re.search(r'"scavio>=(\d+)\.(\d+)\.(\d+)"', PYPROJECT.read_text(encoding="utf-8"))
    assert match is not None, "pyproject.toml must pin a `scavio>=X.Y.Z` floor"
    assert tuple(int(part) for part in match.groups()) >= MINIMUM_SCAVIO


@pytest.mark.skipif("SCAVIO_API_KEY" not in os.environ, reason="requires live API key")
async def test_live_search():
    """One live call against api.scavio.dev (set SCAVIO_API_KEY to run)."""
    tool = ScavioSearchTool(client=AsyncScavioClient(api_key=os.environ["SCAVIO_API_KEY"]))
    results = await tool("pydantic ai agent framework")
    assert len(results) > 0
    first = results[0]
    assert first["url"].startswith("http")
    assert first["title"]
    assert first["domain"]
