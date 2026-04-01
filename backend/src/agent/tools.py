from __future__ import annotations

from typing import Iterable

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.prebuilt.tool_node import ToolRuntime
from langgraph.types import Command

from agent.utils import require_env_var

_TOOL_REGISTRY: list[BaseTool] = []


def register_tool(t: BaseTool) -> BaseTool:
    """Register a tool for collection.

    Args:
        t: The tool instance.

    Returns:
        The same tool instance.
    """
    _TOOL_REGISTRY.append(t)
    return t


def get_tools() -> list[BaseTool]:
    """Return all registered tools in a stable order.

    Returns:
        A list of tools sorted by tool name for deterministic binding.
    """
    return sorted(_TOOL_REGISTRY, key=lambda t: t.name)


def _format_tavily_results(results: Iterable[dict]) -> str:
    lines: list[str] = []
    for r in results:
        url = r.get("url")
        title = (r.get("title") or "source").strip()
        content = (r.get("content") or "").strip()
        if not url:
            continue
        if content:
            lines.append(f"- {content} [{title}]({url})")
        else:
            lines.append(f"- [{title}]({url})")
    return "\n".join(lines) if lines else "未找到可用的搜索结果。"


def _effort_to_limits(effort: str) -> tuple[int, int]:
    effort = (effort or "medium").lower()
    if effort == "low":
        return 1, 1
    if effort == "high":
        return 5, 10
    return 3, 3


@register_tool
@tool("web_search")
def web_search(query: str) -> str:
    """Search the web and return a compact markdown list of sources.

    Args:
        query: User query for web search.

    Returns:
        Markdown bullets with snippets and clickable sources.
    """
    require_env_var("TAVILY_API_KEY")
    from tavily import TavilyClient

    client = TavilyClient(api_key=require_env_var("TAVILY_API_KEY"))
    search = client.search(
        query=str(query or ""),
        max_results=5,
        search_depth="advanced",
    )
    results = search.get("results", []) or []
    return _format_tavily_results(results)


@register_tool
@tool("handoff_research")
def handoff_research(
    query: str,
    effort: str = "medium",
    model: str = "qwen-plus",
    runtime: ToolRuntime = None,
) -> Command:
    """Handoff to the research sub-flow by returning a Command.

    Args:
        query: Research topic.
        effort: Research intensity, one of low/medium/high.
        model: Reasoning model identifier.
        runtime: Injected runtime with tool_call_id and state.

    Returns:
        A Command that routes to the research sub-graph and updates the state.
    """
    tool_call_id = runtime.tool_call_id if runtime else "tool_call"
    initial_search_query_count, max_research_loops = _effort_to_limits(effort)

    update = {
        "messages": [ToolMessage(content="进入研究流程。", tool_call_id=tool_call_id)],
        "initial_search_query_count": initial_search_query_count,
        "max_research_loops": max_research_loops,
        "reasoning_model": str(model or "qwen-plus"),
        "research_loop_count": 0,
        "search_query": [],
        "web_research_result": [],
        "sources_gathered": [],
    }
    if query:
        update["search_query"] = []
    return Command(goto="generate_query", update=update)


TOOLS = get_tools()

