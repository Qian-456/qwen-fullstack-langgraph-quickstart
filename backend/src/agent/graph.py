from __future__ import annotations

from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt.tool_node import ToolNode, tools_condition

from agent.configuration import Configuration
from agent.state import OverallState
from agent.subgraph import (
    continue_to_web_research,
    evaluate_research,
    finalize_answer,
    generate_query,
    reflection,
    web_research,
)
from agent.utils import require_env_var
from agent.prompts import agent_system_prompt_template
from agent.tools import TOOLS

load_dotenv()

def init_query_node(state: OverallState, config: RunnableConfig) -> dict[str, Any]:
    """Initialize state.query from the most recent HumanMessage at graph start."""
    if state.get("query"):
        return {}
    last_human = next(
        (
            m
            for m in reversed(state.get("messages", []))
            if isinstance(m, HumanMessage)
        ),
        None,
    )
    if last_human and isinstance(getattr(last_human, "content", None), str):
        if last_human.content.strip():
            return {"query": last_human.content.strip()}
    return {}


def agent_node(state: OverallState, config: RunnableConfig) -> dict[str, Any]:
    """Call the tool-calling agent model and append its message to state."""
    configurable = Configuration.from_runnable_config(config)
    require_env_var("DASHSCOPE_API_KEY")
    from langchain_community.chat_models import ChatTongyi
    from langchain_community.chat_models import ChatTongyi

    llm = ChatTongyi(
        model=configurable.reflection_model,
        temperature=0.2,
        max_retries=2,
    ).bind_tools(TOOLS)

    default_effort = state.get("effort") or "medium"
    default_model = state.get("reasoning_model") or configurable.reflection_model
    system_prompt = agent_system_prompt_template.format(
        default_effort=default_effort,
        default_model=default_model,
    )
    messages = [SystemMessage(content=system_prompt), *state["messages"]]
    ai: AIMessage = llm.invoke(messages)
    return {"messages": [ai]}


builder = StateGraph(OverallState, config_schema=Configuration)

builder.add_node("init_query", init_query_node)
builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(TOOLS))

builder.add_node("generate_query", generate_query)
builder.add_node("web_research", web_research)
builder.add_node("reflection", reflection)
builder.add_node("finalize_answer", finalize_answer)

builder.add_edge(START, "init_query")
builder.add_edge("init_query", "agent")
builder.add_conditional_edges(
    "agent",
    tools_condition,
    {"tools": "tools", "__end__": END},
)
builder.add_edge("tools", "agent")

builder.add_conditional_edges(
    "generate_query", continue_to_web_research, ["web_research"]
)
builder.add_edge("web_research", "reflection")
builder.add_conditional_edges(
    "reflection", evaluate_research, ["web_research", "finalize_answer"]
)
builder.add_edge("finalize_answer", END)

graph = builder.compile(name="agent-main-graph")
