"""Catalog tools: every Scavio endpoint. HTTP is stubbed: no key or network."""

import json

import pytest
from scavio import ScavioClient

from pydantic_scavio import scavio_agent_tools, scavio_platform_tools


def by_name(tools):
    return {t.name: t for t in tools}


async def test_agent_tools_reach_every_endpoint():
    tools = by_name(scavio_agent_tools(client=ScavioClient(api_key='sk_test')))
    assert sorted(tools) == ['call_tool', 'get_tool_details', 'search_tools']
    found = await tools['search_tools'].function(query='etsy ceramic mug')
    assert found['tools'][0]['name'] == 'etsy_search'
    details = await tools['get_tool_details'].function(name='etsy_search')
    assert details['path'] == '/api/v1/etsy/search'
    refused = await tools['call_tool'].function(name='etsy_search')
    assert 'needs query' in json.dumps(refused)
    assert tools['call_tool'].function_schema.json_schema['required'] == ['name']


async def test_platform_tools_one_per_endpoint(monkeypatch):
    c = ScavioClient(api_key='sk_test')
    seen = []

    def fake_call(name, args=None):
        seen.append((name, args))
        return {'data': {}}

    monkeypatch.setattr(c.tools, 'call', fake_call)
    tools = by_name(scavio_platform_tools(['costco', 'Home Depot'], client=c))
    assert 'scavio_costco_gas' in tools and 'scavio_homedepot_clearance' in tools
    clearance = tools['scavio_homedepot_clearance']
    assert 'credit' in clearance.description
    assert 'store_id' in clearance.function_schema.json_schema['required']
    await clearance.function(store_id='1103')
    assert seen == [('homedepot_clearance', {'store_id': '1103'})]


async def test_errors_come_back_as_data(monkeypatch):
    c = ScavioClient(api_key='sk_test')

    def boom(name, args=None):
        raise RuntimeError('upstream down')

    monkeypatch.setattr(c.tools, 'call', boom)
    tools = by_name(scavio_platform_tools('homedepot', client=c))
    assert await tools['scavio_homedepot_clearance'].function(store_id='1') == {'error': 'upstream down'}


def test_unknown_platform_fails_loudly():
    with pytest.raises(Exception, match='Unknown platform'):
        scavio_platform_tools('not-a-site', client=ScavioClient(api_key='sk_test'))


def test_missing_key(monkeypatch):
    monkeypatch.delenv('SCAVIO_API_KEY', raising=False)
    with pytest.raises(ValueError):
        scavio_agent_tools()
