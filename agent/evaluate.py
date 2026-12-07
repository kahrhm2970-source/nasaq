"""Evaluate the live analysis step (AgentService.analyze_project) against hand-written briefs.

Each case in data/eval/analysis_cases_v1.json holds an Arabic brief and the outcomes a reviewer
expects: project type, city, numbers, delivery preference, services and their states, exclusions,
suggestions and out-of-catalog requests. Scoring is deterministic code; no model grades a model.

The command line always uses the live OpenAI model and refuses to run without OPENAI_API_KEY.
Tests call ``run_evaluation`` with an explicitly injected fake model; such a report is marked
simulated and must never be presented as a live result.

    python -m agent.evaluate [--repeat 3] [--case F01 --case E02] [--quick] [--workers 4] [--out-dir eval_results]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from nasaq_contract import catalog as service_catalog
from nasaq_contract.cities import CITY_LABELS_AR
from nasaq_contract.validation import REQUIREMENT_SOURCES, REQUIREMENT_STATES

from .model import ModelError

DEFAULT_CASES = Path(__file__).resolve().parents[1] / "data" / "eval" / "analysis_cases_v1.json"
NUMERIC_FIELDS = ("budget_sar", "deadline_days", "start_in_days", "duration_minutes")
EXPECT_KEYS = {"project_type", "city", "delivery_preference", "clarifying_question", "required",
               "forbidden_active", "max_inferred", "min_inferred", "suggestions_within",
               "unmapped_contains", "max_requirements", "max_explicit_active", *NUMERIC_FIELDS}
CASE_STATES = REQUIREMENT_STATES - {"confirmed"}
# --quick: the cases that failed in the first live run (2026-12-07) plus passing controls from
# each sector, to check a change quickly. A full run is still needed before reporting a score.
QUICK_CASES = ("F05", "E02", "E04", "E05", "H01", "H02", "T01", "F01", "F02", "F03", "E01", "M01", "X02")


# ---------------------------------------------------------------------------- cases
def load_cases(path: str | Path = DEFAULT_CASES) -> dict:
    path = Path(path)
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    doc["_sha256"] = hashlib.sha256(raw).hexdigest()
    return doc


def validate_cases(doc: dict, codes: set | None = None) -> list[str]:
    """Structural check of the case file, so a typo in an expectation cannot pass silently."""
    codes = set(service_catalog.labels()) if codes is None else codes
    errors, seen = [], set()
    for case in doc.get("cases", []):
        cid = case.get("id")
        if not isinstance(cid, str) or cid in seen:
            errors.append(f"invalid or duplicate case id {cid!r}")
            continue
        seen.add(cid)
        if not isinstance(case.get("description_ar"), str) or not case["description_ar"].strip():
            errors.append(f"{cid}: description_ar is required")
        expect = case.get("expect")
        if not isinstance(expect, dict) or not expect:
            errors.append(f"{cid}: expect must be a non-empty object")
            continue
        unknown = set(expect) - EXPECT_KEYS
        if unknown:
            errors.append(f"{cid}: unknown expectation keys {sorted(unknown)}")
        city = expect.get("city")
        if city is not None and city not in CITY_LABELS_AR:
            errors.append(f"{cid}: city must be a canonical name, got {city!r}")
        ptype = expect.get("project_type", None)
        if ptype is not None and not (isinstance(ptype, dict) and set(ptype) <= {"in", "not_in"} and ptype):
            errors.append(f"{cid}: project_type must be null or {{in|not_in: [...]}}")
        if expect.get("delivery_preference") not in (None, "end_to_end", "specialists"):
            errors.append(f"{cid}: invalid delivery_preference")
        for rule in expect.get("required", []):
            options = rule.get("any_of") or [rule.get("code")]
            for code in options:
                if code not in codes:
                    errors.append(f"{cid}: unknown service code {code!r}")
            if rule.get("state") not in CASE_STATES:
                errors.append(f"{cid}: invalid state {rule.get('state')!r}")
            if "source" in rule and rule["source"] not in REQUIREMENT_SOURCES:
                errors.append(f"{cid}: invalid source {rule['source']!r}")
        for code in expect.get("forbidden_active", []):
            if code not in codes:
                errors.append(f"{cid}: unknown forbidden code {code!r}")
        for prefix in expect.get("suggestions_within", []):
            if not any(code == prefix or code.startswith(prefix) for code in codes):
                errors.append(f"{cid}: suggestions_within entry matches no code: {prefix!r}")
    return errors


# ---------------------------------------------------------------------------- scoring
def _rows(project: dict) -> list[dict]:
    return [row for row in project.get("requirements", []) if isinstance(row, dict)]


def _brief(rows: list[dict]) -> list[str]:
    return [f"{row.get('service_code')}:{row.get('state')}:{row.get('source')}" for row in rows]


def _same_number(expected, actual) -> bool:
    if expected is None or actual is None:
        return expected is None and actual is None
    return isinstance(actual, (int, float)) and math.isclose(float(expected), float(actual), abs_tol=1e-6)


def check_case(expect: dict, project: dict) -> list[dict]:
    """Return one result per expectation: {check, category, ok, expected, actual}."""
    results = []

    def add(check, category, ok, expected, actual):
        results.append({"check": check, "category": category, "ok": bool(ok),
                        "expected": expected, "actual": actual})

    rows = _rows(project)
    inferred = [row for row in rows if row.get("source") == "inferred" and row.get("state") == "proposed"]
    explicit_active = [row for row in rows if row.get("source") == "explicit" and row.get("state") == "proposed"]

    if "project_type" in expect:
        rule, actual = expect["project_type"], project.get("project_type")
        if rule is None:
            ok = actual is None
        else:
            ok = actual is not None and actual in rule.get("in", [actual]) and actual not in rule.get("not_in", [])
        add("project_type", "project_type", ok, rule, actual)
    if "city" in expect:
        add("city", "city", project.get("city") == expect["city"], expect["city"], project.get("city"))
    for field in NUMERIC_FIELDS:
        if field in expect:
            add(field, "numbers", _same_number(expect[field], project.get(field)), expect[field], project.get(field))
    if "delivery_preference" in expect:
        actual = project.get("user_delivery_preference")
        add("delivery_preference", "delivery_preference", actual == expect["delivery_preference"],
            expect["delivery_preference"], actual)
    if "clarifying_question" in expect:
        asked = bool(project.get("clarifying_question"))
        add("clarifying_question", "clarification", asked == expect["clarifying_question"],
            expect["clarifying_question"], project.get("clarifying_question"))

    for rule in expect.get("required", []):
        options = rule.get("any_of") or [rule["code"]]
        found = [row for row in rows if row.get("service_code") in options]
        ok = any(row.get("state") == rule["state"] and ("source" not in rule or row.get("source") == rule["source"])
                 for row in found)
        label = "|".join(options)
        add(f"required {label}={rule['state']}", "services", ok,
            {"state": rule["state"], "source": rule.get("source", "any")}, _brief(found) or "missing")
    for code in expect.get("forbidden_active", []):
        active = [row for row in rows if row.get("service_code") == code and row.get("state") == "proposed"]
        add(f"not active {code}", "exclusions", not active, "not proposed", _brief(active) or "absent or inactive")

    if "max_inferred" in expect:
        add("max_inferred", "suggestions", len(inferred) <= expect["max_inferred"], expect["max_inferred"],
            _brief(inferred))
    if "min_inferred" in expect:
        add("min_inferred", "suggestions", len(inferred) >= expect["min_inferred"], expect["min_inferred"],
            _brief(inferred))
    if "suggestions_within" in expect:
        allowed = expect["suggestions_within"]
        off = [row for row in inferred
               if not any(str(row.get("service_code")).startswith(prefix) for prefix in allowed)]
        add("suggestions_within", "suggestions", not off, allowed, _brief(off) or "all within")
    if "max_requirements" in expect:
        add("max_requirements", "services", len(rows) <= expect["max_requirements"], expect["max_requirements"],
            _brief(rows))
    if "max_explicit_active" in expect:
        add("max_explicit_active", "services", len(explicit_active) <= expect["max_explicit_active"],
            expect["max_explicit_active"], _brief(explicit_active))

    unmapped = [quote for quote in project.get("unmapped_requirements", []) if isinstance(quote, str)]
    for needle in expect.get("unmapped_contains", []):
        add(f"unmapped contains {needle}", "out_of_catalog", any(needle in quote for quote in unmapped),
            needle, unmapped or "none")
    return results


# ---------------------------------------------------------------------------- running
def run_evaluation(service, doc: dict, repeat: int = 1, case_ids=None, progress=None, workers: int = 1) -> dict:
    """Run every selected case ``repeat`` times through ``service.analyze_project``.

    With ``workers`` > 1 runs are sent in parallel threads (each analysis is independent); the
    report keeps case order either way."""
    cases = [case for case in doc["cases"] if not case_ids or case["id"] in case_ids]
    missing = set(case_ids or ()) - {case["id"] for case in cases}
    if missing:
        raise ValueError(f"unknown case ids: {sorted(missing)}")
    model = getattr(service, "model", None)
    report = {
        "meta": {
            "cases_version": doc.get("version"), "cases_sha256": doc.get("_sha256"),
            "model": getattr(model, "model", type(model).__name__),
            "is_simulated": getattr(model, "is_simulated", True) is not False,
            "repeat": repeat, "workers": workers,
            "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "runs": [],
    }
    lock = threading.Lock()

    def one(case, attempt):
        run = {"case": case["id"], "sector": case.get("sector"), "attempt": attempt}
        try:
            project = service.analyze_project({"id": f"eval-{case['id']}-{attempt}",
                                               "description_ar": case["description_ar"]})
        except ModelError as exc:  # messages never contain the key or raw bodies
            run.update(error=str(exc), checks=[])
        else:
            run.update(error=None, checks=check_case(case["expect"], project),
                       output={key: project.get(key) for key in (
                           "project_type", "project_type_label_ar", "city", "user_delivery_preference",
                           "clarifying_question", "unmapped_requirements", *NUMERIC_FIELDS)}
                       | {"requirements": _brief(_rows(project))})
        if progress:
            with lock:
                progress(run)
        return run

    tasks = [(case, attempt) for case in cases for attempt in range(1, repeat + 1)]
    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            report["runs"] = list(pool.map(lambda task: one(*task), tasks))
    else:
        report["runs"] = [one(*task) for task in tasks]
    report["summary"] = summarize(report["runs"])
    return report


def summarize(runs: list[dict]) -> dict:
    by_category = defaultdict(lambda: [0, 0])
    by_case = defaultdict(lambda: {"runs": 0, "errors": 0, "passed": 0, "total": 0, "fully_passed_runs": 0})
    outcomes = defaultdict(set)
    passed = total = 0
    for run in runs:
        stats = by_case[run["case"]]
        stats["runs"] += 1
        if run["error"]:
            stats["errors"] += 1
            continue
        ok_all = True
        for check in run["checks"]:
            total += 1
            passed += check["ok"]
            by_category[check["category"]][0] += check["ok"]
            by_category[check["category"]][1] += 1
            stats["passed"] += check["ok"]
            stats["total"] += 1
            ok_all &= check["ok"]
            outcomes[(run["case"], check["check"])].add(check["ok"])
        stats["fully_passed_runs"] += ok_all
    unstable = sorted(f"{case} · {check}" for (case, check), seen in outcomes.items() if len(seen) > 1)
    return {
        "runs": len(runs), "errors": sum(1 for run in runs if run["error"]),
        "checks_passed": passed, "checks_total": total,
        "runs_fully_passed": sum(stats["fully_passed_runs"] for stats in by_case.values()),
        "by_category": {key: {"passed": p, "total": t} for key, (p, t) in sorted(by_category.items())},
        "by_case": dict(by_case),
        "unstable_checks": unstable,
    }


def to_markdown(report: dict) -> str:
    meta, summary = report["meta"], report["summary"]
    kind = "SIMULATED (fake model, not a live result)" if meta["is_simulated"] else "live"
    lines = [
        f"# Agent analysis evaluation — {meta['started_at']}",
        "",
        f"- Model: `{meta['model']}` ({kind})",
        f"- Cases: `{meta['cases_version']}` (sha256 {str(meta['cases_sha256'])[:12]}), repeat {meta['repeat']}, "
        f"{len(summary['by_case'])} cases" + (" (quick subset)" if meta.get("quick") else ""),
        f"- Runs: {summary['runs']}, model errors: {summary['errors']}",
        f"- Runs with every check passed: {summary['runs_fully_passed']} of {summary['runs']}",
        f"- Checks passed: {summary['checks_passed']} of {summary['checks_total']} (runs with errors excluded)",
        "",
        "| Category | Passed | Total |",
        "|---|---|---|",
        *(f"| {key} | {value['passed']} | {value['total']} |" for key, value in summary["by_category"].items()),
        "",
        "| Case | Runs | Errors | Checks passed | Runs fully passed |",
        "|---|---|---|---|---|",
        *(f"| {case} | {s['runs']} | {s['errors']} | {s['passed']}/{s['total']} | {s['fully_passed_runs']} |"
          for case, s in summary["by_case"].items()),
        "",
        "## Failed checks",
        "",
    ]
    failures = [(run, check) for run in report["runs"] for check in run["checks"] if not check["ok"]]
    for run, check in failures:
        lines.append(f"- {run['case']} #{run['attempt']} · {check['check']}: expected "
                     f"`{json.dumps(check['expected'], ensure_ascii=False)}`, got "
                     f"`{json.dumps(check['actual'], ensure_ascii=False)}`")
    if not failures:
        lines.append("- none")
    errors = [run for run in report["runs"] if run["error"]]
    if errors:
        lines += ["", "## Model errors", "", *(f"- {run['case']} #{run['attempt']}: {run['error']}" for run in errors)]
    if summary["unstable_checks"]:
        lines += ["", "## Checks that changed between repeats", "",
                  *(f"- {item}" for item in summary["unstable_checks"])]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------- command line
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the live analysis step against hand-written briefs.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--case", action="append", dest="case_ids", help="run only this case id (repeatable)")
    parser.add_argument("--repeat", type=int, default=1, help="runs per case, to measure stability (1-5)")
    parser.add_argument("--quick", action="store_true", help="only the cases in QUICK_CASES")
    parser.add_argument("--workers", type=int, default=4, help="parallel analyses (1-8)")
    parser.add_argument("--out-dir", default="eval_results")
    args = parser.parse_args(argv)
    if not 1 <= args.repeat <= 5:
        parser.error("--repeat must be between 1 and 5")
    if not 1 <= args.workers <= 8:
        parser.error("--workers must be between 1 and 8")
    if args.quick and args.case_ids:
        parser.error("use either --quick or --case")
    case_ids = list(QUICK_CASES) if args.quick else args.case_ids

    doc = load_cases(args.cases)
    problems = validate_cases(doc)
    if problems:
        print("Case file is invalid:\n" + "\n".join(f"- {p}" for p in problems), file=sys.stderr)
        return 2
    from .service import AgentService  # imported late so --help works without the key

    try:
        service = AgentService()  # live model only; no fallback
    except ModelError as exc:
        print(f"Not run: {exc}", file=sys.stderr)
        return 2

    def progress(run):
        if run["error"]:
            status = f"ERROR {run['error']}"
        else:
            failed = [check["check"] for check in run["checks"] if not check["ok"]]
            status = f"{len(run['checks']) - len(failed)}/{len(run['checks'])} checks"
            if failed:
                status += " · failed: " + "; ".join(failed)
        print(f"{run['case']} #{run['attempt']}: {status}", flush=True)

    report = run_evaluation(service, doc, repeat=args.repeat, case_ids=case_ids, progress=progress,
                            workers=args.workers)
    report["meta"]["quick"] = args.quick
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out_dir / f"agent_eval_{stamp}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    markdown = to_markdown(report)
    (out_dir / f"agent_eval_{stamp}.md").write_text(markdown, encoding="utf-8", newline="\n")
    print("\n" + markdown)
    print(f"Saved: {out_dir / f'agent_eval_{stamp}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
