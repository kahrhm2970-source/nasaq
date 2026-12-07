# Review report: data/staging/cultural_mix_2026-12-07

Counts: providers=6, works=6, works_without_service_codes=0, works_with_flags=1
Database checked: fresh demo DB: python -m backend.app.db.seed --reset --dataset all (temporary file)

## Validation errors (validate_bundle): 0

## Contact-like data (blocking): 0

## Collisions: same id (blocking): 0

## Collisions: same name or domain (check manually): 0

## Duplicates inside the batch: 0

## Records
### PUB-PENGUIN — PenguinCube
source: https://penguincube.com/projects/wayfinding-signage-design-islamic-art-biennale/ (provider_public_website)
city: None | delivery_model: unknown | codes: exhibition.wayfinding
- PUB-PENGUIN-W01 — إرشاد الزوار في بينالي الفنون الإسلامية 2025 (Islamic Arts Biennale wayfinding)
  source: https://penguincube.com/projects/wayfinding-signage-design-islamic-art-biennale/
  evidences: exhibition.wayfinding

### PUB-ESTIA — Estia
source: https://hegraconservation.com/the-project/ (official_public_page)
city: None | delivery_model: unknown | codes: heritage.conservation
- PUB-ESTIA-W01 — مشروع صون الحِجر (Hegra Conservation Project)
  source: https://hegraconservation.com/the-project/
  evidences: heritage.conservation

### PUB-RPDESIGN — R&P Design
source: https://designrp.com/projects/national-museum-of-saudi-arabia-2/ (provider_public_website)
city: None | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.wayfinding
- PUB-RPDESIGN-W01 — المتحف الوطني السعودي (National Museum of Saudi Arabia)
  source: https://designrp.com/projects/national-museum-of-saudi-arabia-2/
  evidences: exhibition.spatial_design, exhibition.wayfinding

### PUB-EYECATCH — Eye-catching Design
source: https://www.eyecatchingdesign.co.uk/project/tujjar-the-merchants-den/ (provider_public_website)
city: None | delivery_model: unknown | codes: theatre.scenic_design, theatre.scenic_fabrication
- PUB-EYECATCH-W01 — ديكور برنامج «تجار» (Tujjar – The Merchants Den)
  source: https://www.eyecatchingdesign.co.uk/project/tujjar-the-merchants-den/
  evidences: theatre.scenic_design, theatre.scenic_fabrication
  ! no year

### PUB-GOPPION — Goppion
source: https://www.goppion.com/projects/the-islamic-arts-biennale-2025-and-all-that-is-in-between (provider_public_website)
city: None | delivery_model: unknown | codes: exhibition.fabrication, exhibition.conservation_support
- PUB-GOPPION-W01 — خزائن العرض في بينالي الفنون الإسلامية 2025 (Islamic Arts Biennale 2025 display cases)
  source: https://www.goppion.com/projects/the-islamic-arts-biennale-2025-and-all-that-is-in-between
  evidences: exhibition.fabrication, exhibition.conservation_support

### PUB-OMA — OMA
source: https://www.oma.com/projects/islamic-arts-biennale-2023 (provider_public_website)
city: None | delivery_model: unknown | codes: exhibition.spatial_design
- PUB-OMA-W01 — سينوغرافيا بينالي الفنون الإسلامية 2023 (Islamic Arts Biennale 2023 scenography)
  source: https://www.oma.com/projects/islamic-arts-biennale-2023
  evidences: exhibition.spatial_design

## Sign-off (review.json)
- no review.json: not reviewed yet
- undecided records: 12

Blocking problems: no
Ready for promotion: no (promotion stays a manual step)
