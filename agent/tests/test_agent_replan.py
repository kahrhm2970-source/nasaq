from ._helpers import run


def test_t04_replans_after_weak_first_search():
    result, tools = run("T04")
    assert result.status == "completed"
    assert tools.count("providers_search") == 2          # re-search happened
    modes = [e.summary_ar for e in result.events if e.tool_name == "providers_search"]
    assert result.recommendations[0].role == "primary"
    assert result.recommendations[0].provider_id == "PROV-003F"
    assert result.recommendations[0].availability == "unknown"
    # completed requirement (script ready) must not be searched
    assert "scriptwriting.film" not in [r.code for r in result.confirmed_requirements if r.state == "confirmed"]


def test_recovers_from_failed_tool():
    result, tools = run("FAIL_SEARCH")
    assert any(e.event_type == "failed_tool" for e in result.events)
    assert result.status == "completed"
