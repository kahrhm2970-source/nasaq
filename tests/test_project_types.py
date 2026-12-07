"""Deterministic project-type normalisation (model spelling variants must not empty the results)."""
import pytest

from matching.retrieval import related_project_types
from nasaq_contract.project_types import KNOWN_PROJECT_TYPES, normalize_project_type


@pytest.mark.parametrize("raw, expected", [
    ("documentary", "documentary"),
    ("film.documentary", "documentary"),          # seen in a live run on 2026-12-07
    ("Documentary Film", "documentary"),
    ("  ACTION-FILM ", "action_film"),
    ("film.action", "action_film"),
    ("theater", "theatre_production"),
    ("museum", "museum_exhibition"),
    ("exhibition.museum_exhibition", "museum_exhibition"),
    ("festival", "festival"),                     # unknown but well-formed: kept, finds no borrowed evidence
    ("فيلم وثائقي", None),                         # free text belongs in project_type_label_ar
    ("", None), ("   ", None), (None, None), (42, None), ("a", None), ("drop table;", None),
])
def test_normalize_project_type(raw, expected):
    assert normalize_project_type(raw) == expected


def test_every_known_type_is_a_fixed_point():
    assert all(normalize_project_type(code) == code for code in KNOWN_PROJECT_TYPES)


def test_retrieval_reads_variants_stored_before_normalisation():
    assert related_project_types("film.documentary") == {"documentary"}
    assert related_project_types("Museum") == {"museum_exhibition", "exhibition"}
