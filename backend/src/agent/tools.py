from __future__ import annotations

from typing import Iterable

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.prebuilt.tool_node import ToolRuntime
from langgraph.types import Command

from agent.utils import require_env_var

_TOOL_REGISTRY: list[BaseTool] = []


def register_tool(t: BaseTool) -> BaseTool:
    """注册工具，供统一收集与装配。

    参数：
        t: 工具实例。

    返回：
        原样返回该工具实例。
    """
    _TOOL_REGISTRY.append(t)
    return t


def get_tools() -> list[BaseTool]:
    """以稳定顺序返回已注册的所有工具。

    返回：
        按工具名排序后的工具列表，用于确定性绑定。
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
    """执行网页搜索并返回紧凑的 Markdown 来源列表。

    参数：
        query: 用于网页搜索的查询文本。

    返回：
        带摘要与可点击来源链接的 Markdown 列表。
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
    """通过返回 Command 将流程移交到研究子流程。

    参数：
        query: 研究问题（当前轮的核心问题文本）。
        effort: 研究强度，可选 low/medium/high。
        model: 推理/研究模型标识。
        runtime: 注入的运行时信息（含 tool_call_id 与 state）。

    返回：
        用于路由到研究子图并更新 state 的 Command。
    """
    tool_call_id = runtime.tool_call_id if runtime else "tool_call"
    initial_search_query_count, max_research_loops = _effort_to_limits(effort)

    update = {
        "messages": [ToolMessage(content="进入研究流程。", tool_call_id=tool_call_id)],
        "query": str(query or ""),
        "initial_search_query_count": initial_search_query_count,
        "max_research_loops": max_research_loops,
        "reasoning_model": str(model or "qwen-plus"),
        "research_loop_count": 0,
        "search_query": [],
        "web_research_result": [],
        "sources_gathered": [],
    }
    return Command(goto="generate_query", update=update)


TOOLS = get_tools()
