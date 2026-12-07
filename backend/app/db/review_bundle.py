"""Human review report for a staged public-source batch (data/staging/<batch_id>/). Writes nothing.

  python -m backend.app.db.review_bundle data/staging/<batch_id>
  python -m backend.app.db.review_bundle data/staging/<batch_id> --json

The batch has the same four files as data/public_sources/nasaq_data_v1/, so validate_bundle /
import_bundle apply unchanged. The report adds what a reviewer needs before promotion:
  - validate_bundle errors, plus a scan for contact details anywhere in the batch;
  - collisions with the current public bundle and the database (same PUB id, same name, same domain)
    and duplicates inside the batch;
  - every record with its source URL, and the service codes each work evidences;
  - weak evidence: works without service codes, without a year (provenance "year", or a year in
    title_ar/scope_ar), sourced from a non-organisation page
    or from a home page; provider codes or end-to-end delivery that no listed work supports;
  - the optional sign-off file review.json (reviewer, date, decision per record).

Exit codes: 0 = no blocking problem (warnings may remain); 1 = validation error, contact data,
same-id collision or invalid review.json; 2 = the batch cannot be read.
Promotion is never automatic: see docs/DATA_COLLECTION.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlparse

from .database import DEFAULT_DB
from .public_import import DEFAULT_BUNDLE, load_bundle, validate_bundle

REVIEW_FILE = "review.json"
DECISIONS = {"approve", "reject", "needs_changes"}
# source_type values a reviewer can accept as an organisation's own or institutional public page.
ORGANISATION_SOURCE_TYPES = {"provider_public_website", "client_public_page", "official_public_page"}
NON_ORGANISATION_DOMAINS = {"linkedin.com", "instagram.com", "facebook.com", "x.com", "twitter.com",
                            "tiktok.com", "youtube.com", "behance.net", "pinterest.com", "medium.com",
                            "wikipedia.org", "google.com", "goo.gl", "bit.ly"}
CONTACT_KEYS = re.compile(r"(e-?mail|phone|mobile|whats ?app|fax|contact|tel(ephone)?)$", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+|00)\d[\d\s-]{7,}\d|\b05\d{8}\b|\b9200\d{5}\b")
YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
NAME_NOISE = re.compile(r"\b(company|co|ltd|llc|est|group|inc|international|sa|ksa|the)\b|شركة|مؤسسة|المحدودة|للتجارة")


def domain(url) -> str:
    host = urlparse(str(url or "")).netloc.lower().split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    return host


def _registered(host: str) -> str:
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in ("com", "org", "net", "gov", "edu") and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def norm_name(name) -> str:
    text = NAME_NOISE.sub(" ", str(name or "").casefold())
    text = re.sub(r"[ً-ْـ]", "", text)  # tashkeel and tatweel
    return re.sub(r"[^\w]+", "", text)


def _walk(value, path):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, f"{path}.{key}")
            if CONTACT_KEYS.search(str(key)):
                yield f"{path}.{key}: contact-like field name"
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from _walk(item, f"{path}[{i}]")
    elif isinstance(value, str):
        if EMAIL.search(value):
            yield f"{path}: looks like an email address"
        if PHONE.search(value):
            yield f"{path}: looks like a phone number"


def contact_findings(bundle: dict) -> list[str]:
    """validate_bundle only whitelists provider fields; this scans every file and value."""
    found = []
    for name in ("providers", "portfolios", "provenance"):
        found.extend(_walk(bundle[name], name))
    return found


def _index(providers, provenance):
    rows = []
    for p in providers:
        src = provenance.get(p["id"], {}) if isinstance(provenance, dict) else {}
        own = src.get("source_type") == "provider_public_website"
        rows.append({"id": p["id"], "name": p.get("name_ar", ""), "norm": norm_name(p.get("name_ar")),
                     "domain": _registered(domain(src.get("source_url"))) if own else ""})
    return rows


def _db_providers(db_path):
    if not db_path or not os.path.exists(db_path):
        return None
    conn = sqlite3.connect(f"file:{Path(db_path).resolve().as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT id, name, source_url, source_kind FROM providers").fetchall()
    finally:
        conn.close()
    return [{"id": i, "name": n, "norm": norm_name(n),
             "domain": _registered(domain(u)) if k == "public_source" and u else ""} for i, n, u, k in rows]


def collisions(batch: list, others: list, label: str) -> tuple[list, list]:
    blocking, warnings = [], []
    for b in batch:
        for o in others:
            if b["id"] == o["id"]:
                blocking.append(f"{b['id']}: same id already in {label} ({o['name']})")
            elif b["norm"] and b["norm"] == o["norm"]:
                warnings.append(f"{b['id']}: same name as {o['id']} in {label} ({o['name']})")
            elif b["domain"] and b["domain"] == o["domain"]:
                warnings.append(f"{b['id']}: same website domain {b['domain']} as {o['id']} in {label}")
    return blocking, warnings


def internal_duplicates(bundle: dict, index: list) -> list[str]:
    found = []
    for i, a in enumerate(index):
        for b in index[i + 1:]:
            if a["norm"] and a["norm"] == b["norm"]:
                found.append(f"{a['id']} and {b['id']}: same name")
            elif a["domain"] and a["domain"] == b["domain"]:
                found.append(f"{a['id']} and {b['id']}: same website domain {a['domain']}")
    seen = {}
    for w in bundle["portfolios"]:
        key = (w.get("provider_id"), norm_name(w.get("title_ar")))
        if key in seen:
            found.append(f"{seen[key]} and {w.get('id')}: same work title for {key[0]}")
        seen[key] = w.get("id")
    return found


def work_flags(work: dict, source: dict) -> list[str]:
    flags = []
    if not work.get("service_codes"):
        flags.append("no service codes: shown, never used as matching evidence")
    # scope_note may quote dates from other sources, so only the record itself or provenance.year count.
    text = " ".join(str(x) for x in (work.get("title_ar"), work.get("scope_ar")))
    if not isinstance(source.get("year"), int) and not YEAR.search(text):
        flags.append("no year")
    flags.extend(source_flags(source))
    if urlparse(str(source.get("source_url", ""))).path in ("", "/"):
        flags.append("source is a home page, not a page for this work")
    return flags


def source_flags(source: dict) -> list[str]:
    flags = []
    if source.get("source_type") not in ORGANISATION_SOURCE_TYPES:
        flags.append(f"non-organisation source_type {source.get('source_type')!r}")
    if _registered(domain(source.get("source_url"))) in NON_ORGANISATION_DOMAINS:
        flags.append(f"non-organisation site {domain(source.get('source_url'))}")
    return flags


def provider_flags(provider: dict, works: list) -> list[str]:
    flags = []
    evidenced = {c for w in works for c in w.get("service_codes", [])}
    unproven = [c for c in provider.get("service_codes", []) if c not in evidenced]
    if unproven:
        flags.append(f"codes not evidenced by any listed work: {unproven}")
    if provider.get("delivery_model") == "end_to_end" and not any(w.get("delivered_end_to_end") for w in works):
        flags.append("delivery_model end_to_end but no work shows delivered_end_to_end")
    if not works:
        flags.append("no works")
    return flags


def check_review(review, record_ids: list) -> tuple[list, dict]:
    """review.json: {"reviewer": str, "date": "YYYY-MM-DD", "decisions": {record_id: {"decision": ..., "note": ...}}}"""
    errors, status = [], {}
    if not isinstance(review, dict):
        return [f"{REVIEW_FILE} must be an object"], status
    if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        errors.append(f"{REVIEW_FILE}: reviewer is required")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(review.get("date", ""))):
        errors.append(f"{REVIEW_FILE}: date must be YYYY-MM-DD")
    decisions = review.get("decisions")
    if not isinstance(decisions, dict):
        return errors + [f"{REVIEW_FILE}: decisions must be an object"], status
    for rid, entry in decisions.items():
        decision = entry.get("decision") if isinstance(entry, dict) else entry
        if rid not in record_ids:
            errors.append(f"{REVIEW_FILE}: decision for unknown record {rid}")
        elif decision not in DECISIONS:
            errors.append(f"{REVIEW_FILE}: {rid}: decision must be one of {sorted(DECISIONS)}")
        else:
            status[rid] = decision
    return errors, status


def review(path, against=DEFAULT_BUNDLE, db=DEFAULT_DB) -> dict:
    path = Path(path)
    bundle = load_bundle(path)
    provenance = bundle["provenance"] if isinstance(bundle["provenance"], dict) else {}
    validation = validate_bundle(bundle)
    contacts = contact_findings(bundle)
    index = _index(bundle["providers"], provenance)
    blocking, warnings = [], []
    if against and Path(against).resolve() != path.resolve():
        current = load_bundle(against)
        b, w = collisions(index, _index(current["providers"], current["provenance"]), f"bundle {Path(against).name}")
        blocking += b
        warnings += w
    db_rows = _db_providers(db)
    if db_rows is not None:
        b, w = collisions(index, db_rows, f"database {db}")
        blocking += b
        warnings += w
    duplicates = internal_duplicates(bundle, index)

    works_by_provider = {}
    for w in bundle["portfolios"]:
        works_by_provider.setdefault(w.get("provider_id"), []).append(w)
    providers = []
    for p in bundle["providers"]:
        src = provenance.get(p.get("id"), {})
        works = []
        for w in works_by_provider.get(p.get("id"), []):
            wsrc = provenance.get(w.get("id"), {})
            works.append({"id": w.get("id"), "title_ar": w.get("title_ar"), "source_url": wsrc.get("source_url"),
                          "service_codes": w.get("service_codes", []),
                          "delivered_end_to_end": w.get("delivered_end_to_end"),
                          "flags": work_flags(w, wsrc)})
        providers.append({"id": p.get("id"), "name_ar": p.get("name_ar"), "source_url": src.get("source_url"),
                          "source_type": src.get("source_type"), "base_city": p.get("base_city"),
                          "delivery_model": p.get("delivery_model"), "service_codes": p.get("service_codes", []),
                          "flags": source_flags(src) + provider_flags(p, works_by_provider.get(p.get("id"), [])),
                          "works": works})

    record_ids = [p.get("id") for p in bundle["providers"]] + [w.get("id") for w in bundle["portfolios"]]
    review_errors, decisions, signoff = [], {}, None
    review_path = path / REVIEW_FILE
    if review_path.exists():
        try:
            signoff = json.loads(review_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            review_errors = [f"{REVIEW_FILE}: invalid JSON ({exc})"]
        else:
            review_errors, decisions = check_review(signoff, record_ids)
    undecided = [rid for rid in record_ids if rid not in decisions]
    weak = sum(bool(w["flags"]) for p in providers for w in p["works"])
    blocked = bool(validation or contacts or blocking or review_errors)
    return {
        "batch": path.as_posix(),
        "counts": {"providers": len(bundle["providers"]), "works": len(bundle["portfolios"]),
                   "works_without_service_codes": sum(not w.get("service_codes") for w in bundle["portfolios"]),
                   "works_with_flags": weak},
        "validation_errors": validation,
        "contact_findings": contacts,
        "collisions_blocking": blocking,
        "collisions_warning": warnings,
        "duplicates_in_batch": duplicates,
        "database_checked": db if db_rows is not None else None,
        "providers": providers,
        "review": {"file_present": signoff is not None, "errors": review_errors,
                   "reviewer": signoff.get("reviewer") if isinstance(signoff, dict) else None,
                   "date": signoff.get("date") if isinstance(signoff, dict) else None,
                   "decisions": {d: sorted(r for r, v in decisions.items() if v == d) for d in sorted(DECISIONS)},
                   "undecided": undecided},
        "blocking": blocked,
        "ready_for_promotion": not blocked and signoff is not None and not undecided
                               and not any(v == "needs_changes" for v in decisions.values()),
    }


def render(report: dict) -> str:
    out = [f"# Review report: {report['batch']}", "",
           "Counts: " + ", ".join(f"{k}={v}" for k, v in report["counts"].items()),
           f"Database checked: {report['database_checked'] or 'none (file not found)'}", ""]
    for title, key in (("Validation errors (validate_bundle)", "validation_errors"),
                       ("Contact-like data (blocking)", "contact_findings"),
                       ("Collisions: same id (blocking)", "collisions_blocking"),
                       ("Collisions: same name or domain (check manually)", "collisions_warning"),
                       ("Duplicates inside the batch", "duplicates_in_batch")):
        items = report[key]
        out.append(f"## {title}: {len(items)}")
        out.extend(f"- {item}" for item in items)
        out.append("")
    out.append("## Records")
    for p in report["providers"]:
        out.append(f"### {p['id']} — {p['name_ar']}")
        out.append(f"source: {p['source_url']} ({p['source_type']})")
        out.append(f"city: {p['base_city']} | delivery_model: {p['delivery_model']} | codes: {', '.join(p['service_codes']) or '—'}")
        out.extend(f"  ! {flag}" for flag in p["flags"])
        for w in p["works"]:
            e2e = " | end_to_end" if w["delivered_end_to_end"] else ""
            out.append(f"- {w['id']} — {w['title_ar']}")
            out.append(f"  source: {w['source_url']}")
            out.append(f"  evidences: {', '.join(w['service_codes']) or '—'}{e2e}")
            out.extend(f"  ! {flag}" for flag in w["flags"])
        out.append("")
    r = report["review"]
    out.append(f"## Sign-off ({REVIEW_FILE})")
    if not r["file_present"]:
        out.append(f"- no {REVIEW_FILE}: not reviewed yet")
    else:
        out.append(f"- reviewer: {r['reviewer']} | date: {r['date']}")
        out.extend(f"- {d}: {', '.join(ids) or '—'}" for d, ids in r["decisions"].items())
        out.extend(f"- error: {e}" for e in r["errors"])
    out.append(f"- undecided records: {len(r['undecided'])}")
    out += ["", f"Blocking problems: {'yes' if report['blocking'] else 'no'}",
            f"Ready for promotion: {'yes' if report['ready_for_promotion'] else 'no'} (promotion stays a manual step)"]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("batch", help="staged batch folder, e.g. data/staging/<batch_id>")
    parser.add_argument("--against", default=str(DEFAULT_BUNDLE), help="current public bundle to compare with")
    parser.add_argument("--db", default=DEFAULT_DB, help="database to compare with (read-only; skipped if missing)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)
    try:
        report = review(args.batch, against=args.against, db=args.db)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"input_error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), file=sys.stderr)
        return 2
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.json else render(report)
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.flush()
    return 1 if report["blocking"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
