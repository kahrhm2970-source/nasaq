"""Checks for the supplementary PDF transcription, not the official shared bundle.

Catalog counts, Arabic names and scenario identifiers below are assertions about
this particular transcription snapshot, not permanent Nasaq system constraints.
The reference requirements are scenario records, not actual LLM extraction output.
"""

import copy
import json
import math
from pathlib import Path
import unittest

from nasaq_contract import confirmed_service_codes
from nasaq_contract.pdf_data import DEFAULT_INPUT, validate_pdf_reference_data


REFERENCE_PATH = (
    Path(__file__).resolve().parents[1]
    / "02_Synthetic_Data"
    / "derived"
    / "pdf_reference_data.json"
)
SERVICE_LIST_FIELDS = (
    "explicit_service_codes",
    "completed_service_codes",
    "candidate_inferred_service_codes",
)
EXPECTED_SNAPSHOT_SERVICES = {
    "film.scriptwriting": "كتابة السيناريو",
    "film.production_management": "إدارة الإنتاج",
    "film.directing": "الإخراج",
    "film.cinematography": "التصوير السينمائي",
    "film.location_sound": "تسجيل الصوت الميداني",
    "film.editing": "المونتاج",
    "film.color_grading": "تصحيح الألوان",
    "film.sound_post": "معالجة الصوت النهائية",
    "film.music_composition": "تأليف موسيقى",
    "film.subtitling": "الترجمة النصية",
    "film.motion_graphics": "موشن جرافيك",
    "film.production_logistics": "لوجستيات الإنتاج",
    "exhibition.spatial_design": "تصميم مساحات المعرض",
    "exhibition.curatorial": "تنسيق المحتوى المعروضي",
    "exhibition.fabrication": "تصنيع وتجهيز وحدات العرض",
    "exhibition.installation": "تركيب التجهيزات",
    "exhibition.lighting": "إضاءة المعرض",
    "exhibition.transport": "نقل التجهيزات",
    "exhibition.wayfinding": "لوحات التوجيه",
    "exhibition.interactive_media": "وسائط تفاعلية",
    "exhibition.exhibit_mounting": "تثبيت المعروضات",
    "exhibition.conservation_support": "دعم حفظ القطع",
    "exhibition.graphic_production": "إنتاج المواد الرسومية",
    "exhibition.project_logistics": "لوجستيات تنفيذ المعرض",
}


class PdfReferenceDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with REFERENCE_PATH.open(encoding="utf-8") as stream:
            cls.snapshot = json.load(stream)

    def setUp(self):
        self.data = copy.deepcopy(self.snapshot)

    def issues(self, data):
        issues = validate_pdf_reference_data(data)
        self.assertIsInstance(issues, list)
        for issue in issues:
            # Diagnostics must be usable, but their wording is not a contract.
            self.assertIsInstance(issue.path, str)
            self.assertIsInstance(issue.message, str)
            self.assertTrue(issue.path)
            self.assertTrue(issue.message)
        return issues

    def assert_valid(self, data):
        self.assertEqual(self.issues(data), [])

    def assert_invalid(self, data):
        self.assertTrue(self.issues(data))

    def test_default_input_is_repo_relative_path_and_real_extract_passes(self):
        self.assertIsInstance(DEFAULT_INPUT, Path)
        self.assertEqual(DEFAULT_INPUT.resolve(), REFERENCE_PATH)
        self.assertTrue(DEFAULT_INPUT.is_file())
        self.assert_valid(self.data)

    def test_exact_transcription_snapshot_catalog_and_project_ids(self):
        services = self.data["services"]
        self.assertEqual(len(services), 24)
        self.assertEqual(
            {service["code"]: service["name_ar"] for service in services},
            EXPECTED_SNAPSHOT_SERVICES,
        )
        for sector in ("film", "exhibition"):
            with self.subTest(sector=sector):
                self.assertEqual(
                    sum(service["sector"] == sector for service in services), 12
                )
        self.assertEqual(len(self.data["projects"]), 2)
        self.assertEqual(
            {project["id"] for project in self.data["projects"]},
            {"PRJ-FILM-001", "PRJ-EXH-001"},
        )
        # An additional valid catalog entry must not violate a fixed-count rule.
        expanded = copy.deepcopy(self.data)
        expanded["services"].append({
            "code": "film.reference_test_only",
            "name_ar": "خدمة مرجعية للاختبار فقط",
            "sector": "film",
            "is_synthetic_demo": True,
        })
        self.assert_valid(expanded)

    def test_provenance_explicitly_identifies_noncanonical_pdf_extract(self):
        self.assertIs(self.data["provenance"]["is_canonical_shared_bundle"], False)
        self.assertEqual(
            self.data["provenance"]["artifact_type"], "pdf_reference_extract"
        )
        invalid_values = {
            "is_canonical_shared_bundle": (True, None, 0, "false", [], {}),
            "artifact_type": ("canonical_shared_bundle", "", None, False, [], {}),
        }
        for field, values in invalid_values.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    data = copy.deepcopy(self.data)
                    data["provenance"][field] = value
                    self.assert_invalid(data)
            with self.subTest(field=field, missing=True):
                data = copy.deepcopy(self.data)
                del data["provenance"][field]
                self.assert_invalid(data)

    def test_service_identity_fields_are_strings_and_prefix_matches_sector(self):
        for service in self.data["services"]:
            with self.subTest(service=service["code"]):
                for field in ("code", "name_ar", "sector"):
                    self.assertIsInstance(service[field], str)
                self.assertEqual(service["code"].split(".", 1)[0], service["sector"])
        for field in ("code", "name_ar", "sector"):
            for value in (None, True, 7, [], {}):
                with self.subTest(field=field, value=value):
                    data = copy.deepcopy(self.data)
                    data["services"][0][field] = value
                    self.assert_invalid(data)
            with self.subTest(field=field, missing=True):
                data = copy.deepcopy(self.data)
                del data["services"][0][field]
                self.assert_invalid(data)
        for index, wrong_sector in ((0, "exhibition"), (12, "film")):
            with self.subTest(index=index, wrong_sector=wrong_sector):
                data = copy.deepcopy(self.data)
                data["services"][index]["sector"] = wrong_sector
                self.assert_invalid(data)

    def test_duplicate_service_codes_and_project_ids_are_rejected(self):
        for collection, identifier in (("services", "code"), ("projects", "id")):
            with self.subTest(collection=collection):
                data = copy.deepcopy(self.data)
                duplicate = copy.deepcopy(data[collection][0])
                # Equality of records is irrelevant: identity alone is unique.
                if collection == "services":
                    duplicate["name_ar"] = "اسم مختلف لنفس الرمز"
                else:
                    duplicate["title_ar"] = "عنوان مختلف لنفس المشروع"
                self.assertEqual(duplicate[identifier], data[collection][0][identifier])
                data[collection].append(duplicate)
                self.assert_invalid(data)

    def test_unknown_service_references_in_every_project_list_are_rejected(self):
        for project_index in range(len(self.data["projects"])):
            for field in SERVICE_LIST_FIELDS:
                with self.subTest(project=project_index, field=field):
                    data = copy.deepcopy(self.data)
                    project = data["projects"][project_index]
                    unknown = project["sector"] + ".missing_reference"
                    project[field].append(unknown)
                    # Keep declaration/requirement agreement intact so this
                    # case tests catalog integrity rather than only coverage.
                    source, state = {
                        "explicit_service_codes": ("explicit", "confirmed"),
                        "completed_service_codes": ("explicit", "completed"),
                        "candidate_inferred_service_codes": ("inferred", "proposed"),
                    }[field]
                    data["reference_requirements_by_project_id"][project["id"]].append({
                        "service_code": unknown, "source": source, "state": state,
                    })
                    self.assert_invalid(data)

    def test_delivery_preference_vocabulary(self):
        for project_index in range(len(self.data["projects"])):
            for value in ("end_to_end", "specialists", "unsure"):
                with self.subTest(project=project_index, valid=value):
                    data = copy.deepcopy(self.data)
                    data["projects"][project_index]["delivery_preference"] = value
                    self.assert_valid(data)
            for value in ("hybrid", "", None, True, [], {}):
                with self.subTest(project=project_index, invalid=value):
                    data = copy.deepcopy(self.data)
                    data["projects"][project_index]["delivery_preference"] = value
                    self.assert_invalid(data)

    def test_project_budget_and_deadline_numeric_limits_exclude_booleans(self):
        cases = (
            ("budget_sar", True, (None, 0, 0.0, 125000, 42.5)),
            ("budget_sar", False, (-1, -0.1, math.nan, math.inf, -math.inf,
                                   True, False, "100000", [], {})),
            ("deadline_days", True, (1, 60, 90)),
            ("deadline_days", False, (0, -1, 1.0, 1.5, None, math.nan, math.inf,
                                      True, False, "90", [], {})),
        )
        for project_index in range(len(self.data["projects"])):
            for field, valid, values in cases:
                for value in values:
                    with self.subTest(project=project_index, field=field,
                                      valid=valid, value=value):
                        data = copy.deepcopy(self.data)
                        data["projects"][project_index][field] = value
                        if valid:
                            self.assert_valid(data)
                        else:
                            self.assert_invalid(data)

    def test_every_service_and_project_requires_literal_demo_true(self):
        for collection in ("services", "projects"):
            for index, record in enumerate(self.data[collection]):
                self.assertIs(record["is_synthetic_demo"], True)
                for value in (False, None, 1, "true"):
                    with self.subTest(collection=collection, index=index, value=value):
                        data = copy.deepcopy(self.data)
                        data[collection][index]["is_synthetic_demo"] = value
                        self.assert_invalid(data)
                with self.subTest(collection=collection, index=index, missing=True):
                    data = copy.deepcopy(self.data)
                    del data[collection][index]["is_synthetic_demo"]
                    self.assert_invalid(data)

    def test_project_service_lists_are_pairwise_disjoint(self):
        pairs = (
            ("explicit_service_codes", "completed_service_codes"),
            ("explicit_service_codes", "candidate_inferred_service_codes"),
            ("completed_service_codes", "candidate_inferred_service_codes"),
        )
        for project in self.data["projects"]:
            for left, right in pairs:
                self.assertTrue(set(project[left]).isdisjoint(project[right]))
        for project_index in range(len(self.data["projects"])):
            for left, right in pairs:
                with self.subTest(project=project_index, left=left, right=right):
                    data = copy.deepcopy(self.data)
                    project = data["projects"][project_index]
                    project[right].append(project[left][0])
                    self.assert_invalid(data)

    def test_requirements_use_known_services_valid_vocabulary_and_unique_codes(self):
        known = {service["code"] for service in self.data["services"]}
        sources = {"explicit", "inferred"}
        states = {"proposed", "confirmed", "completed", "excluded", "conditional"}
        for project_id, requirements in self.data["reference_requirements_by_project_id"].items():
            with self.subTest(project_id=project_id):
                codes = [record["service_code"] for record in requirements]
                self.assertEqual(len(codes), len(set(codes)))
                for record in requirements:
                    self.assertIn(record["service_code"], known)
                    self.assertIn(record["source"], sources)
                    self.assertIn(record["state"], states)
            for field, values in (
                ("service_code", ("film.missing_reference", None, [], {})),
                ("source", ("generated", "", None, True, [], {})),
                ("state", ("approved", "", None, True, [], {})),
            ):
                for value in values:
                    with self.subTest(project_id=project_id, field=field, value=value):
                        data = copy.deepcopy(self.data)
                        data["reference_requirements_by_project_id"][project_id][0][field] = value
                        self.assert_invalid(data)
                with self.subTest(project_id=project_id, field=field, missing=True):
                    data = copy.deepcopy(self.data)
                    del data["reference_requirements_by_project_id"][project_id][0][field]
                    self.assert_invalid(data)
            with self.subTest(project_id=project_id, duplicate=True):
                data = copy.deepcopy(self.data)
                records = data["reference_requirements_by_project_id"][project_id]
                records.append(copy.deepcopy(records[0]))
                self.assert_invalid(data)

    def test_requirements_exactly_cover_declarations_with_original_source_and_state(self):
        expected_by_field = {
            "explicit_service_codes": ("explicit", "confirmed"),
            "completed_service_codes": ("explicit", "completed"),
            "candidate_inferred_service_codes": ("inferred", "proposed"),
        }
        for project in self.data["projects"]:
            project_id = project["id"]
            requirements = self.data["reference_requirements_by_project_id"][project_id]
            expected = {
                code: expected_by_field[field]
                for field in SERVICE_LIST_FIELDS for code in project[field]
            }
            self.assertEqual(len(requirements), len(expected))
            self.assertEqual(
                {record["service_code"]: (record["source"], record["state"])
                 for record in requirements},
                expected,
            )
            for index, record in enumerate(requirements):
                for field, values in (
                    ("source", ("explicit", "inferred")),
                    ("state", ("proposed", "confirmed", "completed", "excluded", "conditional")),
                ):
                    for value in values:
                        if value == record[field]:
                            continue
                        with self.subTest(project_id=project_id, code=record["service_code"],
                                          field=field, value=value):
                            data = copy.deepcopy(self.data)
                            data["reference_requirements_by_project_id"][project_id][index][field] = value
                            self.assert_invalid(data)
            for change in ("missing", "extra"):
                with self.subTest(project_id=project_id, coverage=change):
                    data = copy.deepcopy(self.data)
                    records = data["reference_requirements_by_project_id"][project_id]
                    if change == "missing":
                        records.pop()
                    else:
                        unused = next(service["code"] for service in data["services"]
                                      if service["sector"] == project["sector"]
                                      and service["code"] not in expected)
                        records.append({"service_code": unused, "source": "inferred",
                                        "state": "proposed"})
                    self.assert_invalid(data)

    def test_requirements_cannot_be_missing_or_attached_to_orphan_project(self):
        field = "reference_requirements_by_project_id"
        data = copy.deepcopy(self.data)
        del data[field]
        self.assert_invalid(data)
        for project in self.data["projects"]:
            project_id = project["id"]
            for change in ("missing_key", "empty", "orphan_key"):
                with self.subTest(project_id=project_id, change=change):
                    data = copy.deepcopy(self.data)
                    if change == "missing_key":
                        del data[field][project_id]
                    elif change == "empty":
                        data[field][project_id] = []
                    else:
                        data[field]["PRJ-NOT-IN-EXTRACT"] = copy.deepcopy(data[field][project_id])
                    self.assert_invalid(data)

    def test_conditional_notes_have_existing_project_keys_and_string_arrays(self):
        field = "conditional_notes_by_project_id"
        known_projects = {project["id"] for project in self.data["projects"]}
        for project_id, notes in self.data[field].items():
            self.assertIn(project_id, known_projects)
            self.assertIsInstance(notes, list)
            self.assertTrue(all(isinstance(note, str) for note in notes))
        for project_id in known_projects:
            for notes in ([], ["ملاحظة مرجعية", "ملاحظة إضافية"]):
                with self.subTest(project_id=project_id, valid=notes):
                    data = copy.deepcopy(self.data)
                    data[field][project_id] = notes
                    self.assert_valid(data)
            for notes in (None, "not an array", {}, [None], [7], [True], [[]], [{}]):
                with self.subTest(project_id=project_id, invalid=notes):
                    data = copy.deepcopy(self.data)
                    data[field][project_id] = notes
                    self.assert_invalid(data)
        data = copy.deepcopy(self.data)
        data[field]["PRJ-NOT-IN-EXTRACT"] = []
        self.assert_invalid(data)

    def test_malformed_roots_nested_arrays_maps_and_identifiers_return_issues(self):
        for value in (None, [], [self.data], "invalid", 7, True, {}):
            with self.subTest(root=repr(value)):
                self.assert_invalid(value)
        for field in ("services", "projects"):
            for value in (None, "invalid", {}, 7, [None], ["invalid"], [[]]):
                with self.subTest(field=field, value=value):
                    data = copy.deepcopy(self.data)
                    data[field] = value
                    self.assert_invalid(data)
        for field in ("provenance", "reference_requirements_by_project_id",
                      "conditional_notes_by_project_id"):
            for value in (None, [], "invalid", 7, True):
                with self.subTest(field=field, value=value):
                    data = copy.deepcopy(self.data)
                    data[field] = value
                    self.assert_invalid(data)
        for field in SERVICE_LIST_FIELDS:
            for value in (None, "invalid", {}, 7, [None], [7], [[]], [{}]):
                with self.subTest(project_list=field, value=value):
                    data = copy.deepcopy(self.data)
                    data["projects"][0][field] = value
                    self.assert_invalid(data)
        for value in (None, "invalid", {}, 7, [None], ["invalid"], [[]]):
            with self.subTest(requirement_array=value):
                data = copy.deepcopy(self.data)
                data["reference_requirements_by_project_id"]["PRJ-FILM-001"] = value
                self.assert_invalid(data)
        for value in (None, 7, True, [], {}):
            with self.subTest(project_id=value):
                data = copy.deepcopy(self.data)
                data["projects"][0]["id"] = value
                self.assert_invalid(data)

    def test_validation_does_not_mutate_valid_or_invalid_input(self):
        invalid = copy.deepcopy(self.data)
        invalid["projects"][0]["explicit_service_codes"].append("film.missing_reference")
        invalid["reference_requirements_by_project_id"]["PRJ-FILM-001"][0]["state"] = "confirmed"
        for valid, data in ((True, self.data), (False, invalid)):
            with self.subTest(valid=valid):
                before = copy.deepcopy(data)
                if valid:
                    self.assert_valid(data)
                else:
                    self.assert_invalid(data)
                self.assertEqual(data, before)
                # Repeated validation must not normalize or promote records.
                self.issues(data)
                self.assertEqual(data, before)

    def test_snapshot_confirmed_helper_excludes_completed_and_proposed_needs(self):
        before = copy.deepcopy(self.data)
        expected_confirmed = {
            "PRJ-FILM-001": ["film.cinematography", "film.location_sound", "film.editing"],
            "PRJ-EXH-001": ["exhibition.fabrication", "exhibition.lighting", "exhibition.installation"],
        }
        for project in self.data["projects"]:
            project_id = project["id"]
            with self.subTest(project_id=project_id):
                confirmed = confirmed_service_codes(
                    self.data["reference_requirements_by_project_id"][project_id]
                )
                self.assertEqual(confirmed, expected_confirmed[project_id])
                self.assertTrue(set(confirmed).isdisjoint(project["completed_service_codes"]))
                self.assertTrue(set(confirmed).isdisjoint(project["candidate_inferred_service_codes"]))
                self.assertNotIn("film.scriptwriting", confirmed)
                self.assertNotIn("exhibition.spatial_design", confirmed)
        exhibition = next(project for project in self.data["projects"]
                          if project["id"] == "PRJ-EXH-001")
        self.assertIsNone(exhibition["budget_sar"])
        self.assertEqual(self.data, before)


if __name__ == "__main__":
    unittest.main()
