"""Canonical project-type codes and deterministic normalisation of model output.

Matching filters past works by project type, so a spelling variant from the model
(for example ``film.documentary`` for ``documentary``) silently empties the results.
The model's value is therefore mapped here, in code, before it is stored or used.
"""
from __future__ import annotations

import re

# Types the analysis prompt names, plus the types already used by past works in the data.
KNOWN_PROJECT_TYPES = frozenset({
    "documentary", "action_film", "film", "short_film", "feature_film", "drama",
    "exhibition", "museum_exhibition", "heritage_restoration",
    "music_production", "theatre_production",
})

# Explicit spelling variants only. Anything not listed is kept as-is when it is a valid code.
PROJECT_TYPE_ALIASES = {
    "documentary_film": "documentary", "film_documentary": "documentary",
    "action": "action_film", "action_movie": "action_film", "film_action": "action_film",
    "movie": "film",
    "art_exhibition": "exhibition", "cultural_exhibition": "exhibition",
    "heritage_exhibition": "exhibition",
    "museum": "museum_exhibition",
    "restoration": "heritage_restoration", "heritage_conservation": "heritage_restoration",
    "music": "music_production",
    "theatre": "theatre_production", "theater": "theatre_production",
    "theater_production": "theatre_production", "play": "theatre_production",
}

_CODE = re.compile(r"[a-z][a-z0-9_]{1,59}")


def _canonical(key: str) -> str | None:
    if key in KNOWN_PROJECT_TYPES:
        return key
    return PROJECT_TYPE_ALIASES.get(key)


def normalize_project_type(value) -> str | None:
    """Return a canonical project-type code, or None when the value is not a usable code.

    - Known codes and listed aliases map to the canonical code.
    - A dotted variant (``film.documentary``) maps through its full form, then its last part.
    - Any other well-formed snake_case code is kept: the prompt allows types outside the list,
      and an unknown type then finds no evidence instead of borrowing another type's works.
    - Anything else (free text, Arabic, punctuation) becomes None; the Arabic label is kept separately.
    """
    if not isinstance(value, str):
        return None
    key = re.sub(r"[\s\-]+", "_", value.strip().lower())
    if not key:
        return None
    parts = [part for part in key.split(".") if part]
    candidates = ["_".join(parts), parts[-1]] if len(parts) > 1 else [key]
    for candidate in candidates:
        canonical = _canonical(candidate)
        if canonical:
            return canonical
    return candidates[0] if _CODE.fullmatch(candidates[0]) else None
