import operator
import sys
import types
from typing import TypedDict

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph, add_messages
from langgraph.prebuilt.tool_node import ToolNode
from typing_extensions import Annotated


def test_get_tools_collects_expected_tools():
    from agent.tools import get_tools

    tools = get_tools()
    names = {t.name for t in tools}
    assert "web_search" in names
    assert "handoff_research" in names


def test_tools_have_expected_arg_schemas():
    from agent.tools import get_tools

    tools = {t.name: t for t in get_tools()}

    web_search_schema = tools["web_search"].args_schema
    assert web_search_schema is not None
    assert "query" in web_search_schema.model_fields

    handoff_schema = tools["handoff_research"].args_schema
    assert handoff_schema is not None
    assert "query" in handoff_schema.model_fields
    assert "effort" in handoff_schema.model_fields
    assert "model" in handoff_schema.model_fields
    assert handoff_schema.model_fields["effort"].default == "medium"
    assert handoff_schema.model_fields["model"].default == "qwen-plus"


def test_toolnode_executes_web_search(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-tavily")

    tavily_mod = types.ModuleType("tavily")

    class FakeTavilyClient:
        def __init__(self, api_key: str):
            self.api_key = api_key

        def search(self, query: str, max_results: int, search_depth: str):
            return {
                "results": [
                    {
                        "title": "Alpha",
                        "url": "https://a",
                        "content": f"Result for: {query}",
                    }
                ]
            }

    tavily_mod.TavilyClient = FakeTavilyClient
    sys.modules["tavily"] = tavily_mod

    from agent.tools import get_tools

    builder = StateGraph(dict)
    builder.add_node("tools", ToolNode(get_tools()))
    builder.add_edge(START, "tools")
    builder.add_edge("tools", END)
    graph = builder.compile()

    out = graph.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": "web_search", "args": {"query": "q"}, "id": "c1"}
                    ],
                )
            ]
        }
    )
    assert out["messages"]
    assert "https://a" in out["messages"][-1].content


def test_toolnode_handoff_research_returns_command(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-dashscope")

    from agent.tools import get_tools

    class TestState(TypedDict, total=False):
        messages: Annotated[list, add_messages]
        query: str
        initial_search_query_count: int
        max_research_loops: int
        reasoning_model: str
        research_loop_count: int
        search_query: Annotated[list, operator.add]
        web_research_result: Annotated[list, operator.add]
        sources_gathered: Annotated[list, operator.add]

    builder = StateGraph(TestState)
    tools = get_tools()
    tool_map = {t.name: t for t in tools}
    cmd = tool_map["handoff_research"].invoke(
        {"query": "topic", "effort": "low", "model": "qwen-plus"}
    )
    assert getattr(cmd, "goto", None) == "research"

    builder.add_node("tools", ToolNode(tools))

    def research_node(state: dict) -> dict:
        return {"_research_entry_ran": True}

    builder.add_node("research", research_node)
    builder.add_edge(START, "tools")
    builder.add_conditional_edges("tools", lambda _state: END, ["research", END])
    builder.add_edge("research", END)
    graph = builder.compile()

    out = graph.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "handoff_research",
                            "args": {"query": "topic", "effort": "low", "model": "qwen-plus"},
                            "id": "c2",
                        }
                    ],
                )
            ]
        }
    )

    assert out["messages"]
    assert out.get("initial_search_query_count") == 1
    assert out.get("max_research_loops") == 1
    assert out.get("query") == "topic"
