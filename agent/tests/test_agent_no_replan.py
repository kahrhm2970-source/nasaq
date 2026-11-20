from ._helpers import run


def test_t09_does_not_replan_when_first_search_is_enough():
    result, tools = run("T09")
    assert result.status == "completed"
    assert tools.count("providers_search") == 1


def test_level_service_for_editor_only():
    result, _ = run("T09", text="أحتاج مونتيراً لفيلمي الوثائقي")
    assert result.mode_matching == "level_service"
    assert result.status == "completed"
    assert result.recommendations[0].provider_id == "PROV-011C"
