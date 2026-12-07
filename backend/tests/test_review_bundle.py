"""Offline tests for the staging review CLI (backend/app/db/review_bundle.py). No network."""
import json
import shutil
from pathlib import Path

import pytest

from backend.app.db import review_bundle, seed
from backend.app.db.public_import import DEFAULT_BUNDLE, load_bundle, validate_bundle

STAGED = Path(DEFAULT_BUNDLE).parents[1] / "staging" / "exhibitions_2026-12-07"


def _provider(pid, name, codes, works, delivery="specialist"):
    return {"id": pid, "name_ar": name, "provider_type": "company", "sector_tags": ["exhibition"],
            "base_city": "Riyadh", "service_area_cities": [], "delivery_model": delivery,
            "service_codes": codes, "project_type_tags": ["museum_exhibition"], "portfolio_ids": works,
            "price_status": "quote_required", "availability_status": "unknown", "is_synthetic_demo": False}


def _work(wid, pid, title, codes, scope="معرض دائم 2024"):
    return {"id": wid, "provider_id": pid, "title_ar": title, "sector": "exhibition",
            "project_type": "museum_exhibition", "service_codes": codes, "scope_ar": scope,
            "delivered_end_to_end": False, "is_synthetic_demo": False}


def _source(url, source_type="provider_public_website"):
    return {"source_url": url, "source_type": source_type, "verification": "self_reported"}


def write_batch(path: Path, providers, works, provenance, review=None) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(DEFAULT_BUNDLE) / "services.json", path / "services.json")
    for name, data in (("providers", providers), ("portfolios", works), ("provenance", provenance)):
        (path / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if review is not None:
        (path / "review.json").write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.fixture
def valid_batch(tmp_path):
    return write_batch(
        tmp_path / "batch",
        [_provider("PUB-TESTCO", "Test Exhibits Co", ["exhibition.spatial_design"], ["PUB-TESTCO-W01"])],
        [_work("PUB-TESTCO-W01", "PUB-TESTCO", "معرض اختبار", ["exhibition.spatial_design"])],
        {"PUB-TESTCO": _source("https://testco.example/about"),
         "PUB-TESTCO-W01": _source("https://testco.example/work/one")})


def run(batch, tmp_path, capsys, *extra):
    code = review_bundle.main([str(batch), "--db", str(tmp_path / "missing.sqlite"), *extra])
    return code, capsys.readouterr().out


def test_valid_batch_lists_records_and_writes_nothing(valid_batch, tmp_path, capsys):
    before = sorted(p.name for p in valid_batch.iterdir())
    code, out = run(valid_batch, tmp_path, capsys)
    assert code == 0
    assert "PUB-TESTCO-W01" in out and "https://testco.example/work/one" in out
    assert "evidences: exhibition.spatial_design" in out
    assert "Ready for promotion: no" in out  # no review.json yet
    assert sorted(p.name for p in valid_batch.iterdir()) == before
    report = review_bundle.review(valid_batch, db=str(tmp_path / "missing.sqlite"))
    assert report["blocking"] is False and report["validation_errors"] == []
    assert report["providers"][0]["works"][0]["flags"] == []
    assert report["database_checked"] is None


def test_json_output_is_machine_readable(valid_batch, tmp_path, capsys):
    code, out = run(valid_batch, tmp_path, capsys, "--json")
    assert code == 0 and json.loads(out)["counts"]["providers"] == 1


def test_collisions_with_public_bundle_and_inside_batch(tmp_path, capsys):
    current = load_bundle()
    sabbar = next(p for p in current["providers"] if p["id"] == "PUB-SABBAR")
    batch = write_batch(
        tmp_path / "dup",
        [_provider("PUB-SABBAR", "Other name", [], ["PUB-SABBAR-W09"]),             # same id as v1
         _provider("PUB-SAMENAME", sabbar["name_ar"], [], ["PUB-SAMENAME-W01"]),    # same name as v1
         _provider("PUB-SAMEDOMAIN", "Brand New", [], ["PUB-SAMEDOMAIN-W01"]),      # same site as v1
         _provider("PUB-TWIN", "Brand New Co.", [], ["PUB-TWIN-W01"])],             # same name inside batch
        [_work("PUB-SABBAR-W09", "PUB-SABBAR", "عمل", []),
         _work("PUB-SAMENAME-W01", "PUB-SAMENAME", "عمل", []),
         _work("PUB-SAMEDOMAIN-W01", "PUB-SAMEDOMAIN", "عمل", []),
         _work("PUB-TWIN-W01", "PUB-TWIN", "عمل", [])],
        {"PUB-SABBAR": _source("https://other.example/"), "PUB-SABBAR-W09": _source("https://other.example/w"),
         "PUB-SAMENAME": _source("https://n.example/"), "PUB-SAMENAME-W01": _source("https://n.example/w"),
         "PUB-SAMEDOMAIN": _source("https://www.sabbars.com/about"),
         "PUB-SAMEDOMAIN-W01": _source("https://sabbars.com/w"),
         "PUB-TWIN": _source("https://t.example/"), "PUB-TWIN-W01": _source("https://t.example/w")})
    report = review_bundle.review(batch, db=str(tmp_path / "missing.sqlite"))
    assert report["blocking"] is True
    assert any(c.startswith("PUB-SABBAR: same id") for c in report["collisions_blocking"])
    assert any(c.startswith("PUB-SAMENAME: same name") for c in report["collisions_warning"])
    assert any(c.startswith("PUB-SAMEDOMAIN: same website domain sabbars.com") for c in report["collisions_warning"])
    assert any("PUB-SAMEDOMAIN and PUB-TWIN: same name" in d for d in report["duplicates_in_batch"])
    code, _ = run(batch, tmp_path, capsys)
    assert code == 1


def test_collision_with_database(valid_batch, tmp_path, capsys):
    db = str(tmp_path / "review-demo.sqlite")
    assert seed.main(["--db", db, "--dataset", "public"]) == 0
    capsys.readouterr()
    batch = write_batch(
        tmp_path / "dbdup",
        [_provider("PUB-KCG", "Some Other Name", [], ["PUB-KCG-W99"])],
        [_work("PUB-KCG-W99", "PUB-KCG", "عمل", [])],
        {"PUB-KCG": _source("https://x.example/"), "PUB-KCG-W99": _source("https://x.example/w")})
    report = review_bundle.review(batch, against=None, db=db)
    assert report["database_checked"] == db
    assert any("same id already in database" in c for c in report["collisions_blocking"])
    assert review_bundle.review(valid_batch, db=db)["collisions_blocking"] == []


def test_weak_evidence_is_flagged(tmp_path):
    batch = write_batch(
        tmp_path / "weak",
        [_provider("PUB-WEAK", "Weak Evidence Co", ["exhibition.lighting", "exhibition.fabrication"],
                   ["PUB-WEAK-W01", "PUB-WEAK-W02"], delivery="end_to_end")],
        [_work("PUB-WEAK-W01", "PUB-WEAK", "عمل بلا تفاصيل", [], scope="مدرج في الأعمال"),
         _work("PUB-WEAK-W02", "PUB-WEAK", "جناح", ["exhibition.fabrication"], scope="جناح 2023")],
        {"PUB-WEAK": _source("https://weak.example/"),
         "PUB-WEAK-W01": _source("https://weak.example/"),
         "PUB-WEAK-W02": _source("https://www.linkedin.com/posts/x", source_type="social_post")})
    report = review_bundle.review(batch, db=str(tmp_path / "missing.sqlite"))
    assert report["blocking"] is False  # weak evidence is a warning, not a blocker
    provider = report["providers"][0]
    w1, w2 = provider["works"]
    assert any("no service codes" in f for f in w1["flags"])
    assert "no year" in w1["flags"]
    assert any("home page" in f for f in w1["flags"])
    assert "no year" not in w2["flags"]
    assert any("non-organisation source_type" in f for f in w2["flags"])
    assert any("non-organisation site" in f for f in w2["flags"])
    assert any("exhibition.lighting" in f for f in provider["flags"])
    assert any("end_to_end" in f for f in provider["flags"])
    assert report["counts"]["works_with_flags"] == 2


@pytest.mark.parametrize("tamper, where", [
    (lambda p, w, s: p[0].__setitem__("email", "info@co.example"), "validation_errors"),
    (lambda p, w, s: w[0].__setitem__("contact_phone", "x"), "contact_findings"),
    (lambda p, w, s: w[0].__setitem__("scope_ar", "للتواصل +966 55 123 4567"), "contact_findings"),
    (lambda p, w, s: s["PUB-TESTCO"].__setitem__("note", "studio@co.example"), "contact_findings"),
])
def test_contact_data_is_rejected(tmp_path, capsys, tamper, where):
    providers = [_provider("PUB-TESTCO", "Test Exhibits Co", [], ["PUB-TESTCO-W01"])]
    works = [_work("PUB-TESTCO-W01", "PUB-TESTCO", "معرض", [])]
    provenance = {"PUB-TESTCO": _source("https://testco.example/"),
                  "PUB-TESTCO-W01": _source("https://testco.example/w")}
    tamper(providers, works, provenance)
    batch = write_batch(tmp_path / "contact", providers, works, provenance)
    report = review_bundle.review(batch, db=str(tmp_path / "missing.sqlite"))
    assert report[where] and report["blocking"] is True
    assert run(batch, tmp_path, capsys)[0] == 1


def test_review_file_is_read_and_checked(valid_batch, tmp_path):
    db = str(tmp_path / "missing.sqlite")
    signoff = {"reviewer": "data team", "date": "2026-12-08",
               "decisions": {"PUB-TESTCO": {"decision": "approve"}, "PUB-TESTCO-W01": "approve"}}
    (valid_batch / "review.json").write_text(json.dumps(signoff), encoding="utf-8")
    report = review_bundle.review(valid_batch, db=db)
    assert report["ready_for_promotion"] is True and report["review"]["undecided"] == []

    signoff["decisions"]["PUB-TESTCO-W01"] = "needs_changes"
    (valid_batch / "review.json").write_text(json.dumps(signoff), encoding="utf-8")
    assert review_bundle.review(valid_batch, db=db)["ready_for_promotion"] is False

    signoff["decisions"] = {"PUB-TESTCO": "maybe", "PUB-NOPE": "approve"}
    signoff["date"] = "yesterday"
    (valid_batch / "review.json").write_text(json.dumps(signoff), encoding="utf-8")
    report = review_bundle.review(valid_batch, db=db)
    assert report["blocking"] is True
    errors = " ".join(report["review"]["errors"])
    assert "decision must be one of" in errors and "unknown record PUB-NOPE" in errors and "date" in errors


def test_unreadable_batch_returns_two(tmp_path, capsys):
    (tmp_path / "empty").mkdir()
    assert review_bundle.main([str(tmp_path / "empty")]) == 2


def test_staged_exhibition_batch_validates():
    bundle = load_bundle(STAGED)
    assert validate_bundle(bundle) == []
    assert 8 <= len(bundle["providers"]) <= 15
    assert all(p["id"].startswith("PUB-") and "exhibition" in p["sector_tags"] for p in bundle["providers"])
    assert all(p["price_status"] == "quote_required" and p["availability_status"] == "unknown"
               for p in bundle["providers"])
    assert all(s["verification"] == "self_reported" and s["source_url"].startswith("https://")
               for s in bundle["provenance"].values())
    codes = {c for row in bundle["providers"] + bundle["portfolios"] for c in row["service_codes"]}
    assert all(c.startswith("exhibition.") for c in codes)
    report = review_bundle.review(STAGED, db=None)
    assert report["contact_findings"] == [] and report["collisions_blocking"] == []
    assert report["blocking"] is False and report["ready_for_promotion"] is False  # not signed off
    v1_ids = {p["id"] for p in load_bundle()["providers"]}
    assert v1_ids.isdisjoint(p["id"] for p in bundle["providers"])


def test_staged_cultural_mix_batch_validates_and_does_not_overlap_earlier_data():
    batch = STAGED.parent / "cultural_mix_2026-12-07"
    bundle = load_bundle(batch)
    assert validate_bundle(bundle) == []
    assert all(p["price_status"] == "quote_required" and p["availability_status"] == "unknown"
               and p["delivery_model"] == "unknown" for p in bundle["providers"])
    assert all(s["verification"] == "self_reported" and s["source_url"].startswith("https://")
               for s in bundle["provenance"].values())
    assert all(w["service_codes"] for w in bundle["portfolios"])  # every work evidences a code
    for row in bundle["providers"]:  # provider codes come only from its own works
        works = [w for w in bundle["portfolios"] if w["provider_id"] == row["id"]]
        assert set(row["service_codes"]) <= {c for w in works for c in w["service_codes"]}
    report = review_bundle.review(batch, db=None)
    assert report["contact_findings"] == [] and report["collisions_blocking"] == []
    assert report["blocking"] is False and report["ready_for_promotion"] is False
    earlier = {p["id"] for p in load_bundle()["providers"] + load_bundle(STAGED)["providers"]}
    assert earlier.isdisjoint(p["id"] for p in bundle["providers"])
