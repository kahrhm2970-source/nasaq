from matching import rank_candidates
from ._helpers import fresh_repo


def test_t05_design_only_studio_not_first_when_design_completed():
    fresh_repo()
    rows = rank_candidates("P-EXH-001", ["PROV-004A", "PROV-005B"], "exhibition_v1")
    assert rows[0]["provider_id"] == "PROV-005B" and rows[0]["eligible_primary"]
    studio = next(r for r in rows if r["provider_id"] == "PROV-004A")
    assert studio["covered_service_codes"] == [] and not studio["eligible_primary"]


def test_t07_lighting_only_is_not_integrated_match():
    fresh_repo()
    r = next(x for x in rank_candidates("P-EXH-001", ["PROV-003E", "PROV-005B"], "exhibition_v1")
             if x["provider_id"] == "PROV-003E")
    assert not r["eligible_primary"]
    assert r["covered_service_codes"] == ["exhibition.lighting"]
    assert "exhibition.production" in r["gap_service_codes"]


def test_scores_are_repeatable_and_ordered_by_policy():
    fresh_repo()
    a = rank_candidates("P-DOC-001", ["PROV-007J", "PROV-003F", "PROV-001A"], "documentary_v1")
    b = rank_candidates("P-DOC-001", ["PROV-001A", "PROV-003F", "PROV-007J"], "documentary_v1")
    assert a == b
    assert [r["provider_id"] for r in a][:2] == ["PROV-003F", "PROV-007J"]
    assert a[0]["technical_fit_score"] == 1.0 and a[1]["technical_fit_score"] == 0.95
    assert not next(r for r in a if r["provider_id"] == "PROV-001A")["eligible_primary"]


def test_reasons_reference_real_evidence_owned_by_provider():
    repo = fresh_repo()
    r = rank_candidates("P-DOC-001", ["PROV-003F"], "documentary_v1")[0]
    owned = {e["id"] for e in repo.portfolio_for("PROV-003F")}
    assert r["refs_evidence"] and set(r["refs_evidence"]) <= owned
    assert all(isinstance(x, str) and x for x in r["reasons"])


def test_sensitivity_removing_portfolio_or_service_lowers_fit():
    fresh_repo()
    base = rank_candidates("P-DOC-001", ["PROV-003F"], "documentary_v1")[0]["technical_fit_score"]

    fresh_repo(lambda d: d["portfolio"].__setitem__(
        slice(None), [e for e in d["portfolio"] if e["provider_id"] != "PROV-003F"]))
    no_pf = rank_candidates("P-DOC-001", ["PROV-003F"], "documentary_v1")[0]
    assert no_pf["technical_fit_score"] < base and not no_pf["eligible_primary"]

    def drop_service(d):
        for p in d["providers"]:
            if p["id"] == "PROV-003F":
                p["services"] = [s for s in p["services"] if s != "production.film"]
    fresh_repo(drop_service)
    no_svc = rank_candidates("P-DOC-001", ["PROV-003F"], "documentary_v1")[0]
    assert no_svc["technical_fit_score"] < base and no_svc["gap_service_codes"] == ["production.film"]


def test_unknown_policy_and_ids_rejected():
    fresh_repo()
    for args in (("P-DOC-001", ["PROV-003F"], "invented_v9"), ("P-DOC-001", ["PROV-999"], "documentary_v1")):
        try:
            rank_candidates(*args)
            assert False
        except (ValueError, KeyError):
            pass


def test_specialist_delivery_preference_is_scored_and_explained():
    fresh_repo()
    specialist, company = rank_candidates('P-EDIT-001', ['PROV-003F', 'PROV-011C'], 'documentary_v1')
    assert specialist['provider_id'] == 'PROV-011C' and company['provider_id'] == 'PROV-003F'
    assert specialist['technical_fit_score'] > company['technical_fit_score']
    for row in (specialist, company):
        delivery = next(item for item in row['score_criteria'] if item['label_ar'] == 'ملاءمة طريقة التنفيذ')
        assert delivery['note_ar'] and delivery['points'] == 25 * row['score_breakdown']['delivery']
