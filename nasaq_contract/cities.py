"""Canonical city names and deterministic normalisation of model or user input.

The city check compares the project's city with the provider's records, which use English
names (``Riyadh``, ``Jeddah``). A model or user writing ``الرياض``, ``riyadh`` or ``Jiddah``
would otherwise fail that check for every provider. Normalisation is applied in code to the
city *field* only; it never guesses a city from the free-text description.
"""
from __future__ import annotations

import re

# Canonical English name -> Arabic label. Major Saudi cities; the data currently uses Riyadh and Jeddah.
CITY_LABELS_AR = {
    "Riyadh": "الرياض", "Jeddah": "جدة", "Makkah": "مكة المكرمة", "Madinah": "المدينة المنورة",
    "Dammam": "الدمام", "Khobar": "الخبر", "Dhahran": "الظهران", "Taif": "الطائف", "Abha": "أبها",
    "Tabuk": "تبوك", "Hail": "حائل", "Buraydah": "بريدة", "Jazan": "جازان", "Najran": "نجران",
    "AlUla": "العلا",
}

# Explicit spelling variants (English transliterations and common Arabic forms).
_ALIASES = {
    "Riyadh": ["riyad", "ar riyadh", "الرياض", "رياض"],
    "Jeddah": ["jeddah", "jedda", "jiddah", "jidda", "جدة", "جده"],
    "Makkah": ["mecca", "makka", "makkah al mukarramah", "مكة", "مكه", "مكة المكرمة", "مكه المكرمه"],
    "Madinah": ["medina", "madina", "al madinah", "madinah al munawwarah", "المدينة المنورة", "المدينه المنوره"],
    "Dammam": ["damam", "الدمام"],
    "Khobar": ["al khobar", "alkhobar", "الخبر"],
    "Dhahran": ["zahran", "الظهران"],
    "Taif": ["at taif", "الطائف", "الطايف"],
    "Abha": ["أبها", "ابها"],
    "Tabuk": ["tabouk", "تبوك"],
    "Hail": ["haïl", "ha'il", "حائل", "حايل"],
    "Buraydah": ["buraidah", "buraida", "بريدة", "بريده"],
    "Jazan": ["jizan", "gizan", "جازان", "جيزان"],
    "Najran": ["نجران"],
    "AlUla": ["al ula", "al-ula", "ula", "العلا", "العُلا"],
}

_DIACRITICS = re.compile(r"[ً-ْـ]")  # harakat and tatweel


def _fold(text: str) -> str:
    """Lower-case Latin, unify common Arabic letter variants, and collapse separators."""
    text = _DIACRITICS.sub("", text.strip().lower())
    text = text.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}))
    text = re.sub(r"[\s\-_'’.]+", " ", text).strip()
    return re.sub(r"^al ", "", text) if text.isascii() else text


_LOOKUP: dict[str, str] = {}
for _name, _variants in _ALIASES.items():
    for _variant in [_name, CITY_LABELS_AR[_name], *_variants]:
        _LOOKUP[_fold(_variant)] = _name

# Single-word Arabic names long enough to tolerate one substituted letter (e.g. الرياص -> الرياض).
_FUZZY = {key: name for key, name in _LOOKUP.items() if not key.isascii() and " " not in key and len(key) >= 5}


def _one_substitution(a: str, b: str) -> bool:
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1


def normalize_city(value) -> str | None:
    """Return the canonical English city name, the trimmed input when the city is unknown, or None.

    - Known names and listed spellings (Arabic or English, any case, with or without "Al") map to
      the canonical name.
    - A single-word Arabic name of 5+ letters with exactly one substituted letter maps to the only
      city it is that close to (the field is known to hold a city, so this is a typo, not a guess).
    - An unknown city is kept as written: it then matches no provider instead of being replaced.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    key = _fold(value)
    if key in _LOOKUP:
        return _LOOKUP[key]
    close = {name for fuzzy, name in _FUZZY.items() if _one_substitution(key, fuzzy)}
    if len(close) == 1:
        return close.pop()
    return value.strip()


def city_label_ar(value) -> str | None:
    """Arabic label for display; unknown cities are shown as written."""
    city = normalize_city(value)
    return CITY_LABELS_AR.get(city, city) if city else None
