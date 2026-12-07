# Agent analysis evaluation — 2026-12-07T19:12:35+00:00

- Model: `gpt-4.1-mini` (live)
- Cases: `analysis_cases_v1` (sha256 16028e6d58ae), repeat 2, 13 cases (quick subset)
- Runs: 26, model errors: 0
- Runs with every check passed: 17 of 26
- Checks passed: 140 of 152 (runs with errors excluded)

| Category | Passed | Total |
|---|---|---|
| city | 18 | 18 |
| delivery_preference | 4 | 4 |
| exclusions | 11 | 12 |
| numbers | 14 | 14 |
| out_of_catalog | 4 | 6 |
| project_type | 24 | 26 |
| services | 53 | 58 |
| suggestions | 12 | 14 |

| Case | Runs | Errors | Checks passed | Runs fully passed |
|---|---|---|---|---|
| F01 | 2 | 0 | 14/14 | 2 |
| F02 | 2 | 0 | 19/20 | 1 |
| F03 | 2 | 0 | 12/12 | 2 |
| F05 | 2 | 0 | 12/12 | 2 |
| E01 | 2 | 0 | 16/16 | 2 |
| E02 | 2 | 0 | 12/14 | 0 |
| E04 | 2 | 0 | 11/12 | 1 |
| E05 | 2 | 0 | 10/10 | 2 |
| H01 | 2 | 0 | 5/6 | 1 |
| H02 | 2 | 0 | 3/8 | 0 |
| M01 | 2 | 0 | 10/10 | 2 |
| T01 | 2 | 0 | 8/10 | 0 |
| X02 | 2 | 0 | 8/8 | 2 |

## Failed checks

- F02 #2 · required film.music_composition=excluded: expected `{"state": "excluded", "source": "explicit"}`, got `"missing"`
- E02 #1 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E02 #2 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E04 #2 · suggestions_within: expected `["exhibition.", "film.editing", "film.directing", "film.motion_graphics", "film.sound_post", "film.location_sound"]`, got `["film.scriptwriting:proposed:inferred"]`
- H01 #2 · suggestions_within: expected `["heritage.", "exhibition.conservation_support"]`, got `["exhibition.project_logistics:proposed:inferred"]`
- H02 #1 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #1 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `["heritage.conservation:proposed:inferred"]`
- H02 #2 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #2 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- H02 #2 · not active heritage.restoration: expected `"not proposed"`, got `["heritage.restoration:proposed:inferred"]`
- T01 #1 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`
- T01 #2 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`

## Checks that changed between repeats

- E04 · suggestions_within
- F02 · required film.music_composition=excluded
- H01 · suggestions_within
- H02 · not active heritage.restoration
