from matching import search_providers, inspect_provider
from ._helpers import fresh_repo, ids


def test_t01_003F_found_in_portfolio_with_evidence_no_price_claim():
    fresh_repo()
    rows = search_providers({"project_id": "P-DOC-001"}, "portfolio_and_capabilities")
    row = next(r for r in rows if r["provider_id"] == "PROV-003F")
    assert row["ids_portfolio_supporting"] and row["gaps_potential"] == []
    prof = inspect_provider("PROV-003F")
    assert "price_min_sar" in prof["unknown_fields"]       # never a confirmed price/availability


def test_t04_tag_only_and_portfolio_return_different_sets():
    fresh_repo()
    tag = ids(search_providers({"project_id": "P-DOC-001"}, "tag_only"))
    port = ids(search_providers({"project_id": "P-DOC-001"}, "portfolio_and_capabilities"))
    assert tag != port
    assert "PROV-003F" not in tag and "PROV-003F" in port    # tagged heritage_film, not documentary
    assert search_providers({"project_id": "P-DOC-001", "tags": ["heritage_film"]}, "tag_only")[0]["provider_id"] == "PROV-003F"


def test_retrieval_has_no_score_and_is_repeatable():
    fresh_repo()
    a = search_providers({"project_id": "P-DOC-001"}, "portfolio_and_capabilities")
    b = search_providers({"project_id": "P-DOC-001"}, "portfolio_and_capabilities")
    assert a == b and all("technical_fit_score" not in r for r in a)


def test_invalid_mode_rejected():
    fresh_repo()
    try:
        search_providers({"project_id": "P-DOC-001"}, "everything")
        assert False
    except ValueError:
        pass
