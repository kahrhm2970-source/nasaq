# Agent analysis evaluation — 2026-12-07T19:04:53+00:00

- Model: `gpt-4.1-mini` (live)
- Cases: `analysis_cases_v1` (sha256 16028e6d58ae), repeat 3
- Runs: 60, model errors: 1
- Runs with every check passed: 42 of 60
- Checks passed: 302 of 325 (runs with errors excluded)

| Category | Passed | Total |
|---|---|---|
| city | 35 | 35 |
| clarification | 3 | 3 |
| delivery_preference | 9 | 9 |
| exclusions | 29 | 30 |
| numbers | 36 | 36 |
| out_of_catalog | 2 | 8 |
| project_type | 56 | 59 |
| services | 112 | 121 |
| suggestions | 20 | 24 |

| Case | Runs | Errors | Checks passed | Runs fully passed |
|---|---|---|---|---|
| F01 | 3 | 0 | 21/21 | 3 |
| F02 | 3 | 0 | 28/30 | 1 |
| F03 | 3 | 0 | 17/18 | 2 |
| F04 | 3 | 0 | 21/21 | 3 |
| F05 | 3 | 0 | 18/18 | 3 |
| E01 | 3 | 0 | 24/24 | 3 |
| E02 | 3 | 0 | 18/21 | 0 |
| E03 | 3 | 0 | 21/21 | 3 |
| E04 | 3 | 0 | 15/18 | 0 |
| E05 | 3 | 0 | 11/15 | 1 |
| E06 | 3 | 0 | 12/12 | 3 |
| H01 | 3 | 0 | 8/9 | 2 |
| H02 | 3 | 0 | 5/12 | 0 |
| M01 | 3 | 0 | 15/15 | 3 |
| M02 | 3 | 0 | 9/9 | 3 |
| T01 | 3 | 1 | 8/10 | 0 |
| X01 | 3 | 0 | 9/9 | 3 |
| X02 | 3 | 0 | 12/12 | 3 |
| X03 | 3 | 0 | 18/18 | 3 |
| X04 | 3 | 0 | 12/12 | 3 |

## Failed checks

- F02 #1 · required film.music_composition=excluded: expected `{"state": "excluded", "source": "explicit"}`, got `"missing"`
- F02 #2 · required film.music_composition=excluded: expected `{"state": "excluded", "source": "explicit"}`, got `"missing"`
- F03 #1 · max_explicit_active: expected `0`, got `["film.scriptwriting:proposed:explicit", "film.production_management:proposed:explicit", "film.directing:proposed:explicit", "film.cinematography:proposed:explicit", "film.location_sound:proposed:explicit", "film.editing:proposed:explicit", "film.color_grading:proposed:explicit", "film.sound_post:proposed:explicit"]`
- E02 #1 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E02 #2 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E02 #3 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E04 #1 · suggestions_within: expected `["exhibition.", "film.editing", "film.directing", "film.motion_graphics", "film.sound_post", "film.location_sound"]`, got `["film.production_management:proposed:inferred"]`
- E04 #2 · suggestions_within: expected `["exhibition.", "film.editing", "film.directing", "film.motion_graphics", "film.sound_post", "film.location_sound"]`, got `["film.scriptwriting:proposed:inferred"]`
- E04 #3 · suggestions_within: expected `["exhibition.", "film.editing", "film.directing", "film.motion_graphics", "film.sound_post", "film.location_sound"]`, got `["film.production_management:proposed:inferred", "film.scriptwriting:proposed:inferred"]`
- E05 #1 · unmapped contains تأمين: expected `"تأمين"`, got `"none"`
- E05 #1 · unmapped contains تسويق: expected `"تسويق"`, got `"none"`
- E05 #2 · unmapped contains تأمين: expected `"تأمين"`, got `"none"`
- E05 #2 · unmapped contains تسويق: expected `"تسويق"`, got `"none"`
- H01 #3 · suggestions_within: expected `["heritage.", "exhibition.conservation_support"]`, got `["exhibition.project_logistics:proposed:inferred", "exhibition.spatial_design:proposed:inferred"]`
- H02 #1 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #1 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `["heritage.conservation:proposed:inferred"]`
- H02 #1 · not active heritage.restoration: expected `"not proposed"`, got `["heritage.restoration:proposed:inferred"]`
- H02 #2 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #2 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `["heritage.conservation:proposed:inferred"]`
- H02 #3 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #3 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- T01 #2 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`
- T01 #3 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`

## Model errors

- T01 #1: Invalid requirements analysis: requirements contain an invalid or repeated service entry.

## Checks that changed between repeats

- E05 · unmapped contains تأمين
- E05 · unmapped contains تسويق
- F02 · required film.music_composition=excluded
- F03 · max_explicit_active
- H01 · suggestions_within
- H02 · not active heritage.restoration
