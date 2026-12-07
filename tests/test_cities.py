"""Deterministic city normalisation: spellings must not fail the city check for every provider."""
import pytest

from matching.filtering import check_constraints
from nasaq_contract.cities import CITY_LABELS_AR, city_label_ar, normalize_city


@pytest.mark.parametrize("raw, expected", [
    ("Riyadh", "Riyadh"), ("riyadh", "Riyadh"), ("  RIYADH ", "Riyadh"), ("Ar Riyadh", "Riyadh"),
    ("الرياض", "Riyadh"), ("الرياص", "Riyadh"),          # one substituted letter, seen in a live description
    ("Jiddah", "Jeddah"), ("جده", "Jeddah"), ("جدّة", "Jeddah"),
    ("Mecca", "Makkah"), ("مكة المكرمة", "Makkah"),
    ("Al-Khobar", "Khobar"), ("al khobar", "Khobar"),
    ("AlUla", "AlUla"), ("Al Ula", "AlUla"), ("العُلا", "AlUla"),
    ("Yanbu", "Yanbu"), ("ينبع", "ينبع"),                # unknown: kept as written, never replaced
    ("", None), ("   ", None), (None, None), (7, None),
])
def test_normalize_city(raw, expected):
    assert normalize_city(raw) == expected


def test_canonical_names_are_fixed_points_and_labelled():
    assert all(normalize_city(name) == name for name in CITY_LABELS_AR)
    assert city_label_ar("riyadh") == "الرياض" and city_label_ar("Yanbu") == "Yanbu"


def test_short_names_get_no_typo_tolerance():
    # جدة has 3 letters: a one-letter change is another word, so it stays unknown.
    assert normalize_city("جدب") == "جدب"


def _city_check(project_city, provider_city, areas=()):
    provider = {"city": provider_city, "cities_served": list(areas)}
    return check_constraints(provider, {"city": project_city})["city"]["status"]


def test_city_check_compares_normalised_names():
    assert _city_check("riyadh", "Riyadh") == "met"          # legacy lower-case project row
    assert _city_check("الرياض", "Riyadh") == "met"
    assert _city_check("Riyadh", None, ["jeddah", "الرياض"]) == "met"
    assert _city_check("Jeddah", "Riyadh") == "failed"
