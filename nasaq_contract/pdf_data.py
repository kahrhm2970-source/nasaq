"""Validate our PDF reference extract, NOT the pending canonical shared bundle."""
import argparse
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict
import json
import math
from pathlib import Path
import sys
from typing import Any

from .validation import (
    DELIVERY_PREFERENCES, REQUIREMENT_SOURCES, REQUIREMENT_STATES,
    ValidationIssue, confirmed_service_codes,
)

DEFAULT_INPUT = Path(__file__).resolve().parents[1] / "02_Synthetic_Data" / "derived" / "pdf_reference_data.json"
SERVICE_ARRAYS = ("explicit_service_codes", "completed_service_codes", "candidate_inferred_service_codes")


def validate_pdf_reference_data(data: Any) -> list[ValidationIssue]:
    """Check the internal extraction artifact's consistency without mutation.

    Counts are descriptive, never general minimums. This does not validate
    provider records, full JSON Schema, matching behavior, or an AI runtime.
    """
    issues: list[ValidationIssue] = []

    def issue(path: str, message: str) -> None:
        issues.append(ValidationIssue(path, message))

    def obj(value: Any, path: str) -> Mapping:
        if not isinstance(value, Mapping):
            issue(path, "Expected an object.")
            return {}
        return value

    def array(value: Any, path: str) -> list:
        if not isinstance(value, list):
            issue(path, "Expected an array.")
            return []
        return value

    def text(value: Any, path: str) -> bool:
        if not isinstance(value, str) or not value.strip():
            issue(path, "Expected a nonempty string.")
            return False
        return True

    def vocab(value: Any, allowed: frozenset, path: str) -> None:
        if not isinstance(value, str) or value not in allowed:
            issue(path, "Value is outside the PDF-defined vocabulary.")

    if not isinstance(data, Mapping):
        return [ValidationIssue("$", "Expected a PDF reference extraction object.")]
    provenance = obj(data.get("provenance"), "$.provenance")
    if provenance.get("is_canonical_shared_bundle") is not False:
        issue("$.provenance.is_canonical_shared_bundle", "This derived artifact must not claim to be the original shared bundle.")
    if provenance.get("artifact_type") != "pdf_reference_extract":
        issue("$.provenance.artifact_type", "Expected an explicitly PDF-derived artifact.")
    text(provenance.get("source_pdf"), "$.provenance.source_pdf")

    known_services: dict[str, Mapping] = {}
    for index, raw in enumerate(array(data.get("services"), "$.services")):
        path = f"$.services[{index}]"
        record = obj(raw, path)
        code = record.get("code")
        code_valid = text(code, path + ".code")
        text(record.get("name_ar"), path + ".name_ar")
        sector = record.get("sector")
        sector_valid = text(sector, path + ".sector")
        if code_valid:
            if code in known_services:
                issue(path + ".code", "Duplicate service code.")
            known_services[code] = record
            if sector_valid and (not code.startswith(sector + ".") or len(code) <= len(sector) + 1):
                issue(path + ".code", "Service prefix must agree with its sector.")
        if record.get("is_synthetic_demo") is not True:
            issue(path + ".is_synthetic_demo", "Extracted demo services must be explicitly marked true.")

    def code_array(value: Any, path: str) -> set[str]:
        codes: set[str] = set()
        for index, code in enumerate(array(value, path)):
            item_path = f"{path}[{index}]"
            if not text(code, item_path):
                continue
            if code not in known_services:
                issue(item_path, "Unknown service reference.")
            if code in codes:
                issue(item_path, "Duplicate service reference.")
            codes.add(code)
        return codes

    projects: dict[str, Mapping] = {}
    project_code_groups: dict[str, dict[str, set[str]]] = {}
    for index, raw in enumerate(array(data.get("projects"), "$.projects")):
        path = f"$.projects[{index}]"
        project = obj(raw, path)
        project_id = project.get("id")
        id_valid = text(project_id, path + ".id")
        if id_valid:
            if project_id in projects:
                issue(path + ".id", "Duplicate project id.")
            projects[project_id] = project
        for name in ("title_ar", "description_ar", "sector", "project_type", "city"):
            text(project.get(name), path + "." + name)
        vocab(project.get("delivery_preference"), DELIVERY_PREFERENCES, path + ".delivery_preference")
        if project.get("is_synthetic_demo") is not True:
            issue(path + ".is_synthetic_demo", "Reference projects must be explicitly marked synthetic.")
        budget = project.get("budget_sar")
        if budget is not None:
            valid = type(budget) in (int, float)
            if valid:
                try:
                    valid = math.isfinite(budget) and budget >= 0
                except (OverflowError, ValueError):
                    valid = False
            if not valid:
                issue(path + ".budget_sar", "Budget must be null or a finite nonnegative number, not a boolean.")
        deadline = project.get("deadline_days")
        if type(deadline) is not int or deadline <= 0:
            issue(path + ".deadline_days", "These reference scenarios require a positive integer duration.")
        groups = {key: code_array(project.get(key), path + "." + key) for key in SERVICE_ARRAYS}
        for first_index, first in enumerate(SERVICE_ARRAYS):
            for second in SERVICE_ARRAYS[first_index + 1:]:
                if groups[first] & groups[second]:
                    issue(path, "Explicit, completed and inferred reference services must not overlap.")
        if id_valid:
            project_code_groups[project_id] = groups

    requirements_map = obj(data.get("reference_requirements_by_project_id"), "$.reference_requirements_by_project_id")
    for project_id in projects:
        if project_id not in requirements_map:
            issue(f"$.reference_requirements_by_project_id[{project_id!r}]", "Missing requirements for a reference project.")
    for project_id, raw_requirements in requirements_map.items():
        path = f"$.reference_requirements_by_project_id[{project_id!r}]"
        if project_id not in projects:
            issue(path, "Requirements reference a project absent from this extract.")
        seen: set[str] = set()
        groups = project_code_groups.get(project_id, {})
        for index, raw in enumerate(array(raw_requirements, path)):
            req_path = f"{path}[{index}]"
            requirement = obj(raw, req_path)
            code = requirement.get("service_code")
            source = requirement.get("source")
            state = requirement.get("state")
            vocab(source, REQUIREMENT_SOURCES, req_path + ".source")
            vocab(state, REQUIREMENT_STATES, req_path + ".state")
            if not text(code, req_path + ".service_code"):
                continue
            if code in seen:
                issue(req_path + ".service_code", "Duplicate requirement for the same reference service.")
            seen.add(code)
            if code not in known_services:
                issue(req_path + ".service_code", "Unknown service reference.")
            # These are frozen reference scenarios, NOT user-approved runtime data.
            expected = None
            if code in groups.get("explicit_service_codes", set()):
                expected = ("explicit", "confirmed")
            elif code in groups.get("completed_service_codes", set()):
                expected = ("explicit", "completed")
            elif code in groups.get("candidate_inferred_service_codes", set()):
                expected = ("inferred", "proposed")
            if expected is None:
                issue(req_path, "Requirement is not declared in the reference project service lists.")
            elif (source, state) != expected:
                issue(req_path, "Requirement disagrees with the frozen PDF reference scenario, not a live confirmation.")
        declared = set().union(*groups.values()) if groups else set()
        if seen != declared:
            issue(path, "Requirements must cover exactly the reference project's declared service lists.")

    notes = obj(data.get("conditional_notes_by_project_id"), "$.conditional_notes_by_project_id")
    for project_id, raw_notes in notes.items():
        path = f"$.conditional_notes_by_project_id[{project_id!r}]"
        if project_id not in projects:
            issue(path, "Conditional notes reference an absent project.")
        for index, note in enumerate(array(raw_notes, path)):
            text(note, f"{path}[{index}]")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the supplementary PDF catalog and reference scenarios; not the canonical shared data bundle.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Path to our PDF reference extraction JSON.")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        print(json.dumps({"ok": False, "input_error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    issues = validate_pdf_reference_data(data)
    report: dict[str, Any] = {
        "ok": not issues,
        "validation_scope": "pdf_reference_extract_only",
        "is_canonical_shared_bundle": False,
        "issues": [asdict(issue) for issue in issues],
    }
    if not issues:
        report["service_count"] = len(data["services"])
        report["services_by_sector"] = dict(Counter(row["sector"] for row in data["services"]))
        report["project_count"] = len(data["projects"])
        report["confirmed_reference_service_codes"] = {
            project_id: confirmed_service_codes(requirements)
            for project_id, requirements in data["reference_requirements_by_project_id"].items()
        }
        report["pending_original_files"] = ["shared/contracts/contract_v1_1.schema.json", "shared/contracts/schema_sqlite.sql", "shared/synthetic-data/*.json", "shared/mock-api/*.json", "shared/scripts/*.py"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
