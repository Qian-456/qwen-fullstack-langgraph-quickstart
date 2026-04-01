from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.subgraph import _build_generate_query_prompt


def test_prompt_includes_recent_history_and_current_query_and_excludes_tool_messages():
    state = {
        "query": "CURRENT QUESTION",
        "messages": [
            HumanMessage(content="old q1"),
            AIMessage(content="old a1"),
            ToolMessage(content="tool noise", tool_call_id="t1"),
            HumanMessage(content="old q2"),
            AIMessage(content="old a2"),
        ],
        "initial_search_query_count": 3,
    }

    prompt = _build_generate_query_prompt(
        state=state,
        current_date="April 01, 2026",
        number_queries=3,
        recent_history_messages=4,
    )

    assert "April 01, 2026" in prompt
    assert "Current query:\nCURRENT QUESTION" in prompt
    assert "User: old q2" in prompt
    assert "Assistant: old a2" in prompt
    assert "tool noise" not in prompt


def test_prompt_current_query_comes_from_state_query_not_last_human_message():
    state = {
        "query": "STATE QUERY WINS",
        "messages": [HumanMessage(content="LAST HUMAN BUT SHOULD NOT WIN")],
        "initial_search_query_count": 3,
    }

    prompt = _build_generate_query_prompt(
        state=state,
        current_date="April 01, 2026",
        number_queries=3,
        recent_history_messages=6,
    )

    assert "Current query:\nSTATE QUERY WINS" in prompt
    assert "User: LAST HUMAN BUT SHOULD NOT WIN" in prompt


def test_prompt_does_not_use_research_topic_as_core_input():
    state = {
        "query": "Q",
        "messages": [HumanMessage(content="Q")],
        "initial_search_query_count": 3,
    }

    prompt = _build_generate_query_prompt(
        state=state,
        current_date="April 01, 2026",
        number_queries=3,
        recent_history_messages=6,
    )

    assert "{research_topic}" not in prompt
    assert "research_topic" not in prompt

