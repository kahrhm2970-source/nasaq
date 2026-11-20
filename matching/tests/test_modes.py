from matching import inspect_provider, search_alternatives, search_providers
from matching.repository import active_service_codes
from ._helpers import fresh_repo, ids


def test_t02_editor_only_is_level_service_with_target_code():
    repo = fresh_repo()
    assert repo.get_project("P-EDIT-001")["mode_matching"] == "level_service"
    for mode in ("tag_only", "portfolio_and_capabilities"):
        rows = search_providers({"project_id": "P-EDIT-001"}, mode)
        assert rows and all(r["code_service_target"] == "editing.film" for r in rows)
        assert not (ids(rows) & {"PROV-005B", "PROV-001A"})       # no full film crew


def test_t03_completed_script_not_in_active_services():
    repo = fresh_repo()
    assert active_service_codes(repo.get_project("P-DOC-001")) == ["production.film"]
    assert "scriptwriting.film" not in active_service_codes(repo.get_project("P-DOC-001"))


def test_t08_no_match_returns_empty_or_explained_never_invented():
    repo = fresh_repo()
    rows = search_providers({"project_id": "P-DOC-001", "service_codes": ["production.film"],
                             "tags": ["no_such_tag"]}, "tag_only")
    assert rows == []
    alts = search_alternatives("P-EXH-001", "other_city")
    assert all(a["provider_id"] in {p["id"] for p in repo.list_providers()} and a["difference_note"] for a in alts)


def test_alternatives_are_explained_and_gaps_shown():
    fresh_repo()
    other = search_alternatives("P-DOC-001", "other_city")
    assert [a["provider_id"] for a in other] == ["PROV-007J"] and "غير مؤكدة" in other[0]["difference_note"]
    part = search_alternatives("P-EXH-001", "partial_scope")
    assert any(a["provider_id"] == "PROV-006C" and a["gap_service_codes"] == ["exhibition.installation"] for a in part)
    assert all(a["role"] == "alternative" for a in other + part)


def test_independent_specialists_need_user_approval():
    fresh_repo()
    assert search_alternatives("P-EXH-001", "independent_specialists") == []
    ok = search_alternatives("P-EXH-001", "independent_specialists", user_approved_split=True)
    assert all(a["role"] == "alternative" for a in ok)


def test_ids_valid_and_inspect_consistent_with_source():
    repo = fresh_repo()
    assert repo.validate() == []
    for p in repo.list_providers():
        info = inspect_provider(p["id"])
        assert all(e["provider_id"] == p["id"] for e in info["portfolio"])
        assert info["services"] == p["services"]
