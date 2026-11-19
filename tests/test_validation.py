"""Supplementary semantic contract tests; not a replacement for JSON Schema."""

import copy
import math
import unittest

from nasaq_contract import confirmed_service_codes, validate_match_result


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.service_codes = {
            "film.cinematography",
            "film.editing",
            "film.scriptwriting",
            "film.color_grading",
        }
        self.providers = {
            "PROV-TEST": {
                "id": "PROV-TEST",
                "is_synthetic_demo": True,
                "portfolio_ids": ["PORT-TEST"],
                "service_codes": ["film.cinematography"],
                "price_status": "quote_required",
                "availability_status": "unknown",
            }
        }
        self.portfolios = {
            "PORT-TEST": {
                "id": "PORT-TEST",
                "provider_id": "PROV-TEST",
                "is_synthetic_demo": True,
                "service_codes": ["film.cinematography"],
            }
        }
        self.result = {
            "contract_version": "1.1",
            "project_id": "PRJ-TEST",
            "run_id": "RUN-TEST",
            "run_status": "completed",
            "matching_mode": "project_level",
            "is_synthetic_demo": True,
            "requirements": [
                {
                    "service_code": "film.cinematography",
                    "source": "explicit",
                    "state": "confirmed",
                    "reason_ar": "اختبار",
                }
            ],
            "agent_events": [],
            "recommendations": [
                {
                    "provider_id": "PROV-TEST",
                    "provider_name": "مزود اختبار افتراضي",
                    "provider_type": "company",
                    "base_city": "Riyadh",
                    "recommendation_type": "primary",
                    "target_service_code": None,
                    "covered_service_codes": ["film.cinematography"],
                    "gap_service_codes": [],
                    "technical_fit_score": None,
                    "reasons": ["اختبار فقط"],
                    "tradeoffs": ["السعر والتوفر مجهولان"],
                    "constraint_checks": {
                        "budget": "unknown",
                        "availability": "unknown",
                        "city": "met",
                        "deadline": "unknown",
                    },
                    "evidence_refs": ["PORT-TEST"],
                }
            ],
        }

    def issues(self, result=None, *, demo_only=True):
        issues = validate_match_result(
            self.result if result is None else result,
            service_codes=self.service_codes,
            providers=self.providers,
            portfolios=self.portfolios,
            demo_only=demo_only,
        )
        self.assertIsInstance(issues, list)
        for issue in issues:
            self.assertTrue(hasattr(issue, "path"))
            self.assertTrue(hasattr(issue, "message"))
        return issues

    def assert_valid(self, result=None, *, demo_only=True):
        self.assertEqual(self.issues(result, demo_only=demo_only), [])

    def assert_invalid(self, result=None):
        self.assertTrue(self.issues(result))

    @staticmethod
    def event(sequence=1, *, simulated=True, timestamp=None):
        return {
            "sequence": sequence,
            "run_id": "RUN-TEST",
            "is_simulated": simulated,
            "timestamp": timestamp,
        }

    def add_other_provider(self):
        self.providers["PROV-OTHER"] = {
            "id": "PROV-OTHER",
            "is_synthetic_demo": True,
            "portfolio_ids": ["PORT-OTHER"],
            "service_codes": ["film.cinematography"],
            "price_status": "quote_required",
            "availability_status": "unknown",
        }
        self.portfolios["PORT-OTHER"] = {
            "id": "PORT-OTHER",
            "provider_id": "PROV-OTHER",
            "is_synthetic_demo": True,
            "service_codes": ["film.cinematography"],
        }

    def test_valid_project_level_result(self):
        self.assert_valid()

    def test_valid_service_level_result(self):
        self.result["matching_mode"] = "service_level"
        self.result["recommendations"][0]["target_service_code"] = "film.cinematography"
        self.assert_valid()

    def test_all_final_run_statuses(self):
        for status in (
            "completed", "partial_results", "no_suitable_match", "needs_input", "failed"
        ):
            with self.subTest(status=status):
                result = copy.deepcopy(self.result)
                result["run_status"] = status
                if status != "completed":
                    result["recommendations"] = []
                self.assert_valid(result)

    def test_invalid_matching_mode_and_nonfinal_status(self):
        for field, values in (
            ("matching_mode", ("hybrid", "", None)),
            ("run_status", ("running", "queued", "", None)),
        ):
            for value in values:
                with self.subTest(field=field, value=value):
                    result = copy.deepcopy(self.result)
                    result[field] = value
                    self.assert_invalid(result)

    def test_recommendation_type_enum(self):
        for value in ("primary", "alternative", "fallback", None):
            with self.subTest(value=value):
                result = copy.deepcopy(self.result)
                result["recommendations"][0]["recommendation_type"] = value
                if value in ("primary", "alternative"):
                    self.assert_valid(result)
                else:
                    self.assert_invalid(result)

    def test_project_level_requires_null_target(self):
        for value in ("film.cinematography", "film.editing", ""):
            with self.subTest(value=value):
                result = copy.deepcopy(self.result)
                result["recommendations"][0]["target_service_code"] = value
                self.assert_invalid(result)

    def test_service_level_requires_known_nonnull_target(self):
        for value in (None, "film.nonexistent", "", 7):
            with self.subTest(value=value):
                result = copy.deepcopy(self.result)
                result["matching_mode"] = "service_level"
                result["recommendations"][0]["target_service_code"] = value
                self.assert_invalid(result)

    def test_requirement_source_and_state_enums(self):
        for source in ("explicit", "inferred"):
            for state in ("proposed", "confirmed", "completed", "excluded", "conditional"):
                with self.subTest(source=source, state=state):
                    result = copy.deepcopy(self.result)
                    result["requirements"][0].update(source=source, state=state)
                    self.assert_valid(result)
        for field, value in (("source", "generated"), ("source", None),
                             ("state", "approved"), ("state", None)):
            with self.subTest(field=field, value=value):
                result = copy.deepcopy(self.result)
                result["requirements"][0][field] = value
                self.assert_invalid(result)

    def test_confirmed_codes_filter_deduplicate_and_preserve_order(self):
        requirements = [
            {"service_code": "film.editing", "state": "proposed", "source": "explicit"},
            {"service_code": "film.color_grading", "state": "confirmed", "source": "inferred"},
            {"service_code": "film.cinematography", "state": "confirmed", "source": "explicit"},
            {"service_code": "film.scriptwriting", "state": "completed", "source": "explicit"},
            {"service_code": "film.editing", "state": "excluded", "source": "inferred"},
            {"service_code": "film.scriptwriting", "state": "conditional", "source": "inferred"},
            {"service_code": "film.color_grading", "state": "confirmed", "source": "explicit"},
            {"service_code": "film.editing", "state": "confirmed", "source": "inferred"},
        ]
        before = copy.deepcopy(requirements)
        self.assertEqual(
            confirmed_service_codes(requirements),
            ["film.color_grading", "film.cinematography", "film.editing"],
        )
        self.assertEqual(requirements, before)
        self.assertEqual(confirmed_service_codes([]), [])

    def test_all_service_references_must_exist(self):
        for location in ("requirement", "covered", "gap", "provider", "portfolio"):
            with self.subTest(location=location):
                result = copy.deepcopy(self.result)
                providers = copy.deepcopy(self.providers)
                portfolios = copy.deepcopy(self.portfolios)
                if location == "requirement":
                    result["requirements"][0]["service_code"] = "film.nonexistent"
                elif location == "covered":
                    result["recommendations"][0]["covered_service_codes"] = ["film.nonexistent"]
                elif location == "gap":
                    result["recommendations"][0]["gap_service_codes"] = ["film.nonexistent"]
                elif location == "provider":
                    self.providers["PROV-TEST"]["service_codes"] = ["film.nonexistent"]
                else:
                    self.portfolios["PORT-TEST"]["service_codes"] = ["film.nonexistent"]
                try:
                    self.assert_invalid(result)
                finally:
                    self.providers = providers
                    self.portfolios = portfolios

    def test_all_provider_references_must_exist(self):
        result = copy.deepcopy(self.result)
        result["recommendations"][0]["provider_id"] = "PROV-MISSING"
        with self.subTest(location="recommendation"):
            self.assert_invalid(result)
        self.portfolios["PORT-TEST"]["provider_id"] = "PROV-MISSING"
        with self.subTest(location="portfolio"):
            self.assert_invalid()

    def test_evidence_portfolio_must_exist(self):
        self.result["recommendations"][0]["evidence_refs"] = ["PORT-MISSING"]
        self.assert_invalid()

    def test_evidence_must_belong_to_recommended_provider(self):
        self.add_other_provider()
        self.assert_valid()
        self.result["recommendations"][0]["evidence_refs"] = ["PORT-OTHER"]
        self.assert_invalid()

    def test_provider_portfolio_ids_must_exist_and_belong_to_provider(self):
        self.add_other_provider()
        for portfolio_id in ("PORT-MISSING", "PORT-OTHER"):
            with self.subTest(portfolio_id=portfolio_id):
                self.providers["PROV-TEST"]["portfolio_ids"] = [portfolio_id]
                self.assert_invalid()

    def test_constraint_states_enum(self):
        for constraint in ("budget", "availability", "city", "deadline"):
            for value in ("unknown", "met", "failed", "pending", True, None):
                with self.subTest(constraint=constraint, value=value):
                    result = copy.deepcopy(self.result)
                    result["recommendations"][0]["recommendation_type"] = "alternative"
                    result["recommendations"][0]["constraint_checks"][constraint] = value
                    # Remove epistemic restrictions to isolate the enum rule.
                    self.providers["PROV-TEST"]["price_status"] = "known"
                    self.providers["PROV-TEST"]["availability_status"] = "available"
                    if value in ("met", "failed", "unknown") and isinstance(value, str):
                        self.assert_valid(result)
                    else:
                        self.assert_invalid(result)

    def test_primary_cannot_have_any_failed_constraint(self):
        for constraint in ("budget", "availability", "city", "deadline"):
            with self.subTest(constraint=constraint):
                result = copy.deepcopy(self.result)
                result["recommendations"][0]["constraint_checks"][constraint] = "failed"
                self.assert_invalid(result)

    def test_alternative_can_keep_failed_constraints_visible(self):
        for constraint in ("budget", "availability", "city", "deadline"):
            with self.subTest(constraint=constraint):
                result = copy.deepcopy(self.result)
                recommendation = result["recommendations"][0]
                recommendation["recommendation_type"] = "alternative"
                recommendation["constraint_checks"][constraint] = "failed"
                self.assert_valid(result)
                self.assertEqual(recommendation["constraint_checks"][constraint], "failed")

    def test_quote_required_cannot_claim_budget_met(self):
        for recommendation_type in ("primary", "alternative"):
            with self.subTest(recommendation_type=recommendation_type):
                result = copy.deepcopy(self.result)
                result["recommendations"][0]["recommendation_type"] = recommendation_type
                result["recommendations"][0]["constraint_checks"]["budget"] = "met"
                self.assert_invalid(result)

    def test_unknown_availability_cannot_claim_availability_met(self):
        for recommendation_type in ("primary", "alternative"):
            with self.subTest(recommendation_type=recommendation_type):
                result = copy.deepcopy(self.result)
                result["recommendations"][0]["recommendation_type"] = recommendation_type
                result["recommendations"][0]["constraint_checks"]["availability"] = "met"
                self.assert_invalid(result)

    def test_technical_fit_score_numeric_range_and_finiteness(self):
        valid_values = (None, 0, 100, 0.0, 42.5, 100.0)
        invalid_values = (-1, 100.01, math.nan, math.inf, -math.inf, True, False, "50", [], {})
        for valid, values in ((True, valid_values), (False, invalid_values)):
            for value in values:
                with self.subTest(valid=valid, value=value):
                    result = copy.deepcopy(self.result)
                    result["recommendations"][0]["technical_fit_score"] = value
                    if valid:
                        self.assert_valid(result)
                    else:
                        self.assert_invalid(result)

    def test_provider_must_not_have_technical_fit_score_property(self):
        for value in (None, 50):
            with self.subTest(value=value):
                self.providers["PROV-TEST"]["technical_fit_score"] = value
                self.assert_invalid()

    def test_demo_only_requires_true_on_result_and_all_records(self):
        self.add_other_provider()
        original_result = copy.deepcopy(self.result)
        original_providers = copy.deepcopy(self.providers)
        original_portfolios = copy.deepcopy(self.portfolios)
        for location in ("result", "provider", "portfolio", "unreferenced_provider", "unreferenced_portfolio"):
            for value in (False, None, 1, "true", "missing"):
                with self.subTest(location=location, value=value):
                    self.result = copy.deepcopy(original_result)
                    self.providers = copy.deepcopy(original_providers)
                    self.portfolios = copy.deepcopy(original_portfolios)
                    record = {
                        "result": self.result,
                        "provider": self.providers["PROV-TEST"],
                        "portfolio": self.portfolios["PORT-TEST"],
                        "unreferenced_provider": self.providers["PROV-OTHER"],
                        "unreferenced_portfolio": self.portfolios["PORT-OTHER"],
                    }[location]
                    if value == "missing":
                        del record["is_synthetic_demo"]
                    else:
                        record["is_synthetic_demo"] = value
                    self.assert_invalid()

    def test_demo_only_false_allows_nonsynthetic_records(self):
        self.result["is_synthetic_demo"] = False
        self.providers["PROV-TEST"]["is_synthetic_demo"] = False
        self.portfolios["PORT-TEST"]["is_synthetic_demo"] = False
        self.assert_valid(demo_only=False)
        self.assert_invalid()

    def test_valid_increasing_event_sequence_need_not_be_contiguous(self):
        self.result["agent_events"] = [self.event(1), self.event(3), self.event(10)]
        self.assert_valid()

    def test_event_sequence_strictly_increasing_integers(self):
        for sequences in ((1, 1), (3, 2), (True,), (1.0,), ("1",), (None,)):
            with self.subTest(sequences=sequences):
                result = copy.deepcopy(self.result)
                result["agent_events"] = [self.event(value) for value in sequences]
                self.assert_invalid(result)

    def test_event_run_id_and_simulation_flag(self):
        for field, values in (("run_id", ("RUN-OTHER", None)),
                              ("is_simulated", (1, 0, "true", None))):
            for value in values:
                with self.subTest(field=field, value=value):
                    result = copy.deepcopy(self.result)
                    event = self.event()
                    event[field] = value
                    result["agent_events"] = [event]
                    self.assert_invalid(result)

    def test_simulated_event_requires_null_timestamp(self):
        for timestamp in ("2026-01-01T12:00:00Z", "", 0):
            with self.subTest(timestamp=timestamp):
                result = copy.deepcopy(self.result)
                result["agent_events"] = [self.event(timestamp=timestamp)]
                self.assert_invalid(result)

    def test_real_event_requires_valid_timezone_aware_iso_timestamp(self):
        valid_values = (
            "2026-01-01T12:00:00Z",
            "2026-01-01T12:00:00+03:00",
            "2026-01-01T12:00:00.123456-05:30",
        )
        invalid_values = (
            None, "", "not-a-timestamp", "2026-01-01", "2026-01-01T12:00:00",
            "2026-02-30T12:00:00Z", "2026-01-01T25:00:00Z", 123,
        )
        for valid, values in ((True, valid_values), (False, invalid_values)):
            for timestamp in values:
                with self.subTest(valid=valid, timestamp=timestamp):
                    result = copy.deepcopy(self.result)
                    result["agent_events"] = [self.event(simulated=False, timestamp=timestamp)]
                    if valid:
                        self.assert_valid(result)
                    else:
                        self.assert_invalid(result)

    def test_malformed_root_returns_issues_without_crashing(self):
        for value in (None, [], [self.result], "invalid", 7, True):
            with self.subTest(value=repr(value)):
                issues = validate_match_result(
                    value,
                    service_codes=self.service_codes,
                    providers=self.providers,
                    portfolios=self.portfolios,
                )
                self.assertIsInstance(issues, list)
                self.assertTrue(issues)
                for issue in issues:
                    self.assertTrue(hasattr(issue, "path"))
                    self.assertTrue(hasattr(issue, "message"))

    def test_malformed_nested_shapes_return_issues_without_crashing(self):
        for field in ("requirements", "recommendations", "agent_events"):
            for value in (None, "invalid", {}, [None], ["invalid"], [[]]):
                with self.subTest(field=field, value=value):
                    result = copy.deepcopy(self.result)
                    result[field] = value
                    self.assert_invalid(result)
        for field in ("constraint_checks", "covered_service_codes", "gap_service_codes", "evidence_refs"):
            for value in (None, "invalid", 7):
                with self.subTest(recommendation_field=field, value=value):
                    result = copy.deepcopy(self.result)
                    result["recommendations"][0][field] = value
                    self.assert_invalid(result)
        for field in ("covered_service_codes", "gap_service_codes", "evidence_refs"):
            with self.subTest(unhashable_reference=field):
                result = copy.deepcopy(self.result)
                result["recommendations"][0][field] = [{}]
                self.assert_invalid(result)
        for location in ("provider", "portfolio"):
            for value in (None, [], "invalid"):
                with self.subTest(record=location, value=value):
                    providers = copy.deepcopy(self.providers)
                    portfolios = copy.deepcopy(self.portfolios)
                    if location == "provider":
                        self.providers["PROV-TEST"] = value
                    else:
                        self.portfolios["PORT-TEST"] = value
                    try:
                        self.assert_invalid()
                    finally:
                        self.providers = providers
                        self.portfolios = portfolios


if __name__ == "__main__":
    unittest.main()
