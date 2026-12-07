# Agent analysis evaluation — 2026-12-07T18:44:50+00:00

- Model: `gpt-4.1-mini` (live)
- Cases: `analysis_cases_v1` (sha256 16028e6d58ae), repeat 3
- Runs: 60, model errors: 0
- Runs with every check passed: 43 of 60
- Checks passed: 306 of 330 (runs with errors excluded)

| Category | Passed | Total |
|---|---|---|
| city | 36 | 36 |
| clarification | 3 | 3 |
| delivery_preference | 9 | 9 |
| exclusions | 28 | 30 |
| numbers | 36 | 36 |
| out_of_catalog | 4 | 9 |
| project_type | 57 | 60 |
| services | 114 | 123 |
| suggestions | 19 | 24 |

| Case | Runs | Errors | Checks passed | Runs fully passed |
|---|---|---|---|---|
| F01 | 3 | 0 | 21/21 | 3 |
| F02 | 3 | 0 | 30/30 | 3 |
| F03 | 3 | 0 | 18/18 | 3 |
| F04 | 3 | 0 | 21/21 | 3 |
| F05 | 3 | 0 | 15/18 | 0 |
| E01 | 3 | 0 | 24/24 | 3 |
| E02 | 3 | 0 | 18/21 | 1 |
| E03 | 3 | 0 | 21/21 | 3 |
| E04 | 3 | 0 | 16/18 | 1 |
| E05 | 3 | 0 | 13/15 | 2 |
| E06 | 3 | 0 | 12/12 | 3 |
| H01 | 3 | 0 | 6/9 | 0 |
| H02 | 3 | 0 | 4/12 | 0 |
| M01 | 3 | 0 | 15/15 | 3 |
| M02 | 3 | 0 | 9/9 | 3 |
| T01 | 3 | 0 | 12/15 | 0 |
| X01 | 3 | 0 | 9/9 | 3 |
| X02 | 3 | 0 | 12/12 | 3 |
| X03 | 3 | 0 | 18/18 | 3 |
| X04 | 3 | 0 | 12/12 | 3 |

## Failed checks

- F05 #1 · required film.sound_post=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- F05 #2 · required film.sound_post=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `["film.sound_post:proposed:inferred"]`
- F05 #3 · required film.sound_post=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- E02 #1 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E02 #3 · required exhibition.conservation_support=proposed: expected `{"state": "proposed", "source": "any"}`, got `"missing"`
- E02 #3 · required exhibition.spatial_design=completed: expected `{"state": "completed", "source": "explicit"}`, got `"missing"`
- E04 #2 · suggestions_within: expected `["exhibition.", "film.editing", "film.directing", "film.motion_graphics", "film.sound_post", "film.location_sound"]`, got `["film.scriptwriting:proposed:inferred"]`
- E04 #3 · suggestions_within: expected `["exhibition.", "film.editing", "film.directing", "film.motion_graphics", "film.sound_post", "film.location_sound"]`, got `["film.scriptwriting:proposed:inferred"]`
- E05 #2 · unmapped contains تأمين: expected `"تأمين"`, got `"none"`
- E05 #2 · unmapped contains تسويق: expected `"تسويق"`, got `"none"`
- H01 #1 · suggestions_within: expected `["heritage.", "exhibition.conservation_support"]`, got `["exhibition.project_logistics:proposed:inferred", "exhibition.transport:proposed:inferred"]`
- H01 #2 · suggestions_within: expected `["heritage.", "exhibition.conservation_support"]`, got `["exhibition.project_logistics:proposed:inferred", "exhibition.transport:proposed:inferred"]`
- H01 #3 · suggestions_within: expected `["heritage.", "exhibition.conservation_support"]`, got `["exhibition.project_logistics:proposed:inferred", "exhibition.transport:proposed:inferred"]`
- H02 #1 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #1 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- H02 #1 · not active heritage.restoration: expected `"not proposed"`, got `["heritage.restoration:proposed:inferred"]`
- H02 #2 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `"exhibition"`
- H02 #2 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- H02 #3 · project_type: expected `{"not_in": ["documentary", "film", "exhibition", "music_production"]}`, got `null`
- H02 #3 · required heritage.conservation=proposed: expected `{"state": "proposed", "source": "explicit"}`, got `"missing"`
- H02 #3 · not active heritage.restoration: expected `"not proposed"`, got `["heritage.restoration:proposed:inferred"]`
- T01 #1 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`
- T01 #2 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`
- T01 #3 · unmapped contains الإضاءة: expected `"الإضاءة"`, got `"none"`

## Checks that changed between repeats

- E02 · required exhibition.conservation_support=proposed
- E02 · required exhibition.spatial_design=completed
- E04 · suggestions_within
- E05 · unmapped contains تأمين
- E05 · unmapped contains تسويق
- H02 · not active heritage.restoration
