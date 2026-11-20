from agent.schemas import RunLimits
from agent.tool_registry import ToolRegistry
from ._helpers import run


def test_no_suitable_match_safe_stop():
    result, tools = run("EMPTY")
    assert result.status == "no_suitable_match"
    assert not any(r.role == "primary" for r in result.recommendations)
    assert tools.count("providers_search") <= 3           # 1 + max revisions (2)
    assert all(r.role == "alternative" and r.difference_note for r in result.recommendations)


def test_max_tool_calls_limit():
    result, tools = run("EMPTY", limits=RunLimits(max_tool_calls=2))
    assert len(tools) == 2


def test_needs_input_when_not_confirmed():
    result, tools = run("T04", confirm=lambda reqs, mode: None)
    assert result.status == "needs_input" and tools == []


def test_ambiguous_request_asks_question():
    result, tools = run("T04", text="أريد فيلماً")
    assert result.status == "needs_input" and tools == []


def test_forbidden_tools_blocked():
    reg = ToolRegistry()
    assert reg.call("send_email", {}).ok is False
    assert reg.call("pay", {}).error == "tool_not_allowed"


def test_events_flag_simulated_and_ordered():
    result, _ = run("T04")
    assert all(e.is_simulated for e in result.events)
    assert [e.sequence for e in result.events] == list(range(1, len(result.events) + 1))
