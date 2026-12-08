"""Supplementary PDF-derived semantic checks; NOT the canonical JSON Schema.

References are normalized mappings supplied by the caller. This module makes no
assumptions about the on-disk envelopes of the pending shared data bundle.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any

MATCHING_MODES = frozenset({"project_level", "service_level"})
DELIVERY_PREFERENCES = frozenset({"end_to_end", "specialists", "unsure"})
RECOMMENDATION_TYPES = frozenset({"primary", "alternative"})
REQUIREMENT_SOURCES = frozenset({"explicit", "inferred"})
REQUIREMENT_STATES = frozenset({"proposed", "confirmed", "completed", "excluded", "conditional"})
CONSTRAINT_STATES = frozenset({"met", "failed", "unknown"})
SUPPORTED_CONTRACT_VERSIONS = frozenset({"1.1", "1.2-proposed"})
FINAL_RUN_STATUSES = frozenset({"completed", "partial_results", "no_suitable_match", "needs_input", "failed"})
CONSTRAINT_NAMES = ("budget", "availability", "city", "deadline")
# Present only when the user explicitly required a kind of provider (freelancer or company).
OPTIONAL_CONSTRAINT_NAMES = ("provider_type",)


@dataclass(frozen=True)
class ValidationIssue:
    path: str
    message: str


def confirmed_service_codes(requirements: Sequence[Mapping[str, Any]]) -> list[str]:
    """Select confirmed needs only; never promote proposals or change source.

    Call after validating requirements against the authoritative schema and
    catalog. This selector is not user confirmation or project persistence.
    """
    codes: list[str] = []
    for requirement in requirements:
        if requirement.get("state") == "confirmed":
            code = requirement["service_code"]
            if code not in codes:
                codes.append(code)
    return codes


def validate_match_result(
    result: Any,
    *,
    service_codes: Any,
    providers: Any,
    portfolios: Any,
    demo_only: bool = True,
) -> list[ValidationIssue]:
    """Check stated v1.1 rules and reference ownership, without mutating input.

    All three reference collections are required, so absent references cannot
    silently disable integrity checks. An empty issue list does NOT prove full
    JSON Schema conformity, actual tool execution, or matching quality.
    """
    issues: list[ValidationIssue] = []

    def issue(path: str, message: str) -> None:
        issues.append(ValidationIssue(path, message))

    def obj(value: Any, path: str) -> Mapping:
        if not isinstance(value, Mapping):
            issue(path, "Expected an object.")
            return {}
        return value

    def items(value: Any, path: str) -> list:
        if not isinstance(value, list):
            issue(path, "Expected an array.")
            return []
        return value

    def enum(value: Any, allowed: frozenset, path: str) -> None:
        if not isinstance(value, str) or value not in allowed:
            issue(path, "Value is outside the PDF-defined vocabulary.")

    def nonempty_text(value: Any, path: str) -> bool:
        if not isinstance(value, str) or not value.strip():
            issue(path, "Expected a nonempty string identifier.")
            return False
        return True

    def demo_flag(record: Mapping, path: str) -> None:
        if demo_only and record.get("is_synthetic_demo") is not True:
            issue(path + ".is_synthetic_demo", "Demo data must be explicitly marked true.")

    if not isinstance(result, Mapping):
        return [ValidationIssue("$", "Expected a MatchResult object.")]
    if not isinstance(service_codes, (set, frozenset, list, tuple)):
        issue("references.service_codes", "Expected a finite collection of service-code strings.")
        known_services: set[str] = set()
    else:
        known_services = set()
        for index, code in enumerate(service_codes):
            if nonempty_text(code, f"references.service_codes[{index}]"):
                known_services.add(code)
    provider_map = obj(providers, "references.providers")
    portfolio_map = obj(portfolios, "references.portfolios")

    def service(value: Any, path: str) -> None:
        if nonempty_text(value, path) and value not in known_services:
            issue(path, "Service code is absent from the supplied catalog.")

    def service_list(record: Mapping, key: str, path: str) -> None:
        for index, code in enumerate(items(record.get(key), path + "." + key)):
            service(code, f"{path}.{key}[{index}]")

    # References are checked independently of recommendation selection.
    for provider_id, raw in provider_map.items():
        path = f"references.providers[{provider_id!r}]"
        provider = obj(raw, path)
        if not nonempty_text(provider_id, path):
            continue
        if provider.get("id") != provider_id:
            issue(path + ".id", "Record id must equal its normalized mapping key.")
        demo_flag(provider, path)
        if "technical_fit_score" in provider:
            issue(path + ".technical_fit_score", "Fit belongs to a project run, not a provider record.")
        service_list(provider, "service_codes", path)
        for index, portfolio_id in enumerate(items(provider.get("portfolio_ids"), path + ".portfolio_ids")):
            ref_path = f"{path}.portfolio_ids[{index}]"
            if not nonempty_text(portfolio_id, ref_path):
                continue
            portfolio = portfolio_map.get(portfolio_id)
            if not isinstance(portfolio, Mapping):
                issue(ref_path, "Portfolio reference does not exist or is invalid.")
            elif portfolio.get("provider_id") != provider_id:
                issue(ref_path, "Portfolio belongs to a different provider.")

    for portfolio_id, raw in portfolio_map.items():
        path = f"references.portfolios[{portfolio_id!r}]"
        portfolio = obj(raw, path)
        if not nonempty_text(portfolio_id, path):
            continue
        if portfolio.get("id") != portfolio_id:
            issue(path + ".id", "Record id must equal its normalized mapping key.")
        demo_flag(portfolio, path)
        service_list(portfolio, "service_codes", path)
        owner = portfolio.get("provider_id")
        if nonempty_text(owner, path + ".provider_id") and not isinstance(provider_map.get(owner), Mapping):
            issue(path + ".provider_id", "Portfolio owner is absent from provider references.")

    if result.get("contract_version") not in SUPPORTED_CONTRACT_VERSIONS:
        issue("$.contract_version", "This supplementary validator supports contract versions 1.1 and 1.2-proposed only.")
    nonempty_text(result.get("project_id"), "$.project_id")
    nonempty_text(result.get("run_id"), "$.run_id")
    mode = result.get("matching_mode")
    # A run that stopped before any strategy was executed (needs_input / failed) has no mode.
    if not (mode is None and result.get("run_status") in {"needs_input", "failed"}
            and not result.get("recommendations")):
        enum(mode, MATCHING_MODES, "$.matching_mode")
    enum(result.get("run_status"), FINAL_RUN_STATUSES, "$.run_status")
    demo_flag(result, "$")

    for index, raw in enumerate(items(result.get("requirements"), "$.requirements")):
        path = f"$.requirements[{index}]"
        requirement = obj(raw, path)
        service(requirement.get("service_code"), path + ".service_code")
        enum(requirement.get("source"), REQUIREMENT_SOURCES, path + ".source")
        enum(requirement.get("state"), REQUIREMENT_STATES, path + ".state")

    for index, raw in enumerate(items(result.get("recommendations"), "$.recommendations")):
        path = f"$.recommendations[{index}]"
        recommendation = obj(raw, path)
        provider_id = recommendation.get("provider_id")
        provider: Mapping = {}
        if nonempty_text(provider_id, path + ".provider_id"):
            raw_provider = provider_map.get(provider_id)
            if not isinstance(raw_provider, Mapping):
                issue(path + ".provider_id", "Recommended provider is absent from references.")
            else:
                provider = raw_provider
        kind = recommendation.get("recommendation_type")
        enum(kind, RECOMMENDATION_TYPES, path + ".recommendation_type")
        target = recommendation.get("target_service_code")
        if "target_service_code" not in recommendation:
            issue(path + ".target_service_code", "The route target must be explicit, including null.")
        if mode == "project_level" and target is not None:
            issue(path + ".target_service_code", "Project-level recommendations require null.")
        if mode == "service_level":
            service(target, path + ".target_service_code")
        service_list(recommendation, "covered_service_codes", path)
        service_list(recommendation, "gap_service_codes", path)

        score = recommendation.get("technical_fit_score")
        if score is not None:
            valid_score = type(score) in (int, float)
            if valid_score:
                try:
                    valid_score = math.isfinite(score) and 0 <= score <= 100
                except (OverflowError, ValueError):
                    valid_score = False
            if not valid_score:
                issue(path + ".technical_fit_score", "Expected null or a finite numeric score from 0 to 100, not a probability.")

        checks = obj(recommendation.get("constraint_checks"), path + ".constraint_checks")
        for name in CONSTRAINT_NAMES + tuple(n for n in OPTIONAL_CONSTRAINT_NAMES if n in checks):
            value = checks.get(name)
            enum(value, CONSTRAINT_STATES, path + ".constraint_checks." + name)
            if kind == "primary" and value == "failed":
                issue(path + ".constraint_checks." + name, "A failed constraint cannot be hidden in a primary recommendation.")
        if provider.get("price_status") == "quote_required" and checks.get("budget") == "met":
            issue(path + ".constraint_checks.budget", "A required quote cannot prove that the budget is met.")
        if provider.get("availability_status") == "unknown" and checks.get("availability") == "met":
            issue(path + ".constraint_checks.availability", "Unknown availability cannot be presented as met.")

        for evidence_index, evidence_id in enumerate(items(recommendation.get("evidence_refs"), path + ".evidence_refs")):
            ref_path = f"{path}.evidence_refs[{evidence_index}]"
            if not nonempty_text(evidence_id, ref_path):
                continue
            evidence = portfolio_map.get(evidence_id)
            if not isinstance(evidence, Mapping):
                issue(ref_path, "Evidence portfolio does not exist or is invalid.")
            elif evidence.get("provider_id") != provider_id:
                issue(ref_path, "Evidence belongs to a different provider.")

    previous_sequence: int | None = None
    for index, raw in enumerate(items(result.get("agent_events"), "$.agent_events")):
        path = f"$.agent_events[{index}]"
        event = obj(raw, path)
        sequence = event.get("sequence")
        if type(sequence) is not int:
            issue(path + ".sequence", "Expected an integer event sequence.")
        else:
            if previous_sequence is not None and sequence <= previous_sequence:
                issue(path + ".sequence", "Events must be strictly ordered with no duplicate sequence.")
            previous_sequence = sequence
        if event.get("run_id") != result.get("run_id"):
            issue(path + ".run_id", "Event must belong to this matching run.")
        simulated = event.get("is_simulated")
        timestamp = event.get("timestamp")
        if type(simulated) is not bool:
            issue(path + ".is_simulated", "Event simulation status must be an explicit boolean.")
        elif simulated:
            if timestamp is not None:
                issue(path + ".timestamp", "Mock timestamps must be null, not borrowed from a real run.")
        else:
            try:
                if not isinstance(timestamp, str):
                    raise ValueError("Missing timestamp")
                parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ValueError("Missing timezone")
            except (ValueError, TypeError, OverflowError):
                issue(path + ".timestamp", "A non-simulated event needs a timezone-aware ISO timestamp.")
    return issues
