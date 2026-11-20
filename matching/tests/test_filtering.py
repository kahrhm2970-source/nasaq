from matching import rank_candidates
from matching.filtering import check_constraints
from ._helpers import fresh_repo


def test_t06_budget_and_availability_unknown_with_current_data():
    repo = fresh_repo()
    for pid in ("PROV-003F", "PROV-005B", "PROV-011C"):
        ch = check_constraints(repo.get_provider(pid), repo.get_project("P-DOC-001"))
        assert ch["budget"]["status"] == "unknown" and ch["availability"]["status"] == "unknown"
        assert ch["deadline"]["status"] == "unknown"


def test_city_statuses():
    repo = fresh_repo()
    proj = repo.get_project("P-DOC-001")
    assert check_constraints(repo.get_provider("PROV-003F"), proj)["city"]["status"] == "met"
    assert check_constraints(repo.get_provider("PROV-007J"), proj)["city"]["status"] == "met"   # declared
    assert check_constraints(repo.get_provider("PROV-012D"), proj)["city"]["status"] == "failed"


def test_failed_hard_constraint_blocks_primary():
    def mutate(d):
        d["projects"][0]["budget_sar"] = 1000
        for p in d["providers"]:
            if p["id"] == "PROV-003F":
                p["price_min_sar"] = 5000
    fresh_repo(mutate)
    r = rank_candidates("P-DOC-001", ["PROV-003F"], "documentary_v1")[0]
    assert r["constraint_checks"]["budget"]["status"] == "failed"
    assert r["eligible_primary"] is False
