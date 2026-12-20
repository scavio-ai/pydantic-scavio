# pydantic-scavio

Real-time web data for [Pydantic AI](https://ai.pydantic.dev) agents, powered by [Scavio](https://scavio.dev) — a real-time data API for AI agents with 2,400+ endpoints on 337 platforms (Google, YouTube, Amazon, Walmart, Costco, Target, Home Depot, Reddit, X, TikTok, Instagram, LinkedIn, Zillow, Booking.com, Etsy, GitHub and more) plus an Extract endpoint for any URL.

## Every endpoint, or a curated few

Scavio covers 2,400+ live endpoints on 337 platforms. This package gives a Pydantic AI agent all of them two ways, plus a few hand-written tools:

| Function | What the agent gets |
|---|---|
| `scavio_agent_tools()` | Three tools that reach every endpoint: `search_tools`, `get_tool_details`, `call_tool` |
| `scavio_platform_tools(["costco", "walmart"])` | Every endpoint of the named platforms as its own tool (`scavio_costco_gas`, ...) |
| `scavio_search_tool()` | Google web search returning a clean result list, 1 credit |
| `scavio_heb_*_tool()`, `scavio_kroger_*_tool()`, `scavio_decathlon_*_tool()` | Hand-written grocery and sporting-goods tools |

```python
from pydantic_ai import Agent
from pydantic_scavio import scavio_agent_tools, scavio_platform_tools

# The agent searches for the right endpoint, reads its inputs and calls it.
agent = Agent('openai:gpt-5-mini', tools=scavio_agent_tools())
print(agent.run_sync('What is Costco charging for regular gas near 98052?').output)

# Or every endpoint of a few platforms as its own tool.
retail = Agent('openai:gpt-5-mini', tools=scavio_platform_tools(['costco', 'walmart']))
```

Both read the tool list bundled with the `scavio` package. Searching and reading a tool's details are free; calling a tool bills that endpoint's credits, stated in its description. An input the API refuses comes back with the tool's schema and is not charged, and errors come back as `{'error': ...}`. Keep platform lists short: each tool's definition is sent to the model on every turn, which is what the three agent tools avoid.

The hosted MCP server at `https://mcp.scavio.dev/mcp` serves the same catalog with no install; see the [MCP docs](https://scavio.dev/docs/mcp?utm_source=pydantic-ai&utm_medium=readme).

## Install

```bash
pip install pydantic-scavio
```

Get a free API key (50 one-time signup credits, no monthly refill, no credit card) at [dashboard.scavio.dev](https://dashboard.scavio.dev).

## Usage

```python
from pydantic_ai import Agent
from pydantic_scavio import scavio_search_tool

agent = Agent(
    "openai:gpt-5.5",
    tools=[scavio_search_tool(api_key="sk_live_...")],
    system_prompt="Search the web when you need current information.",
)

result = agent.run_sync("What changed in the latest Pydantic AI release?")
print(result.output)
```

## Fixing parameters for the agent

Parameters you pass to the factory are fixed for all searches and hidden from the LLM's tool schema; parameters you leave unset stay available for the LLM to set per call.

```python
# Always search from the US in English; the LLM only controls the query.
tool = scavio_search_tool(api_key="sk_live_...", country_code="us", language="en")
```

## Sharing a client

```python
from scavio import AsyncScavioClient
from pydantic_scavio import scavio_search_tool

client = AsyncScavioClient(api_key="sk_live_...")
tool = scavio_search_tool(client=client)
```

## Result shape

The tool returns `list[ScavioSearchResult]`:

| Field | Type | Description |
|---|---|---|
| `position` | `int` | Rank of the result on the page |
| `title` | `str` | Result title |
| `url` | `str` | Result URL |
| `domain` | `str` | Result domain |
| `content` | `str` | Snippet |
| `date` | `str \| None` | Publication date when available |

## License

MIT
