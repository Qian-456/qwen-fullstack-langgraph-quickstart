from __future__ import annotations

from typing import Any, cast

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt.tool_node import ToolNode, tools_condition

from agent.configuration import Configuration
from agent.prompts import agent_system_prompt_template
from agent.state import OverallState
from agent.subgraph import subgraph
from agent.tools import TOOLS
from agent.utils import require_env_var

load_dotenv()

def init_query_node(state: OverallState, config: RunnableConfig) -> dict[str, Any]:
    """在图起始阶段从最新一条 HumanMessage 初始化 state.query。"""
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
    if last_human:
        content = last_human.content
        if isinstance(content, str) and content.strip():
            return {"query": content.strip()}
    return {}


def agent_node(state: OverallState, config: RunnableConfig) -> dict[str, Any]:
    """调用支持工具调用的 Agent 模型，并将生成的 AIMessage 追加到 state。"""
    configurable = Configuration.from_runnable_config(config)
    require_env_var("DASHSCOPE_API_KEY")
    from langchain_community.chat_models import ChatTongyi

    llm = cast(Any, ChatTongyi)(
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


builder = cast(Any, StateGraph)(OverallState, config_schema=Configuration)

builder.add_node("init_query", init_query_node)
builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(TOOLS))
builder.add_node("research", subgraph)

builder.add_edge(START, "init_query")
builder.add_edge("init_query", "agent")
builder.add_conditional_edges(
    "agent",
    tools_condition,
    {"tools": "tools", "__end__": END},
)
builder.add_edge("tools", "agent")
builder.add_edge("research", END)

graph = builder.compile(name="agent-main-graph")
