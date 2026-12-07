# Review report: data/staging/exhibitions_2026-12-07

Counts: providers=8, works=23, works_without_service_codes=10, works_with_flags=21
Database checked: fresh demo DB: python -m backend.app.db.seed --reset --dataset all (temporary file)

## Validation errors (validate_bundle): 0

## Contact-like data (blocking): 0

## Collisions: same id (blocking): 0

## Collisions: same name or domain (check manually): 0

## Duplicates inside the batch: 0

## Records
### PUB-CRAFT — Craft
source: https://craft.group/about-page/ (provider_public_website)
city: Riyadh | delivery_model: end_to_end | codes: exhibition.spatial_design, exhibition.curatorial, exhibition.fabrication, exhibition.lighting, exhibition.interactive_media, exhibition.project_logistics
- PUB-CRAFT-W01 — مركز زوار النقل العام بالرياض (Riyadh Public Transit Visitor Center)
  source: https://craft.group/featured_item/riyadh-public-transit-visitor-center/
  evidences: exhibition.spatial_design, exhibition.curatorial, exhibition.fabrication, exhibition.project_logistics | end_to_end
  ! no year
- PUB-CRAFT-W02 — مركز زوار الدرعية – البجيري (Diriyah Visitor Center)
  source: https://craft.group/featured_item/diriyah-visitor-center-2/
  evidences: exhibition.spatial_design, exhibition.fabrication | end_to_end
  ! no year
- PUB-CRAFT-W03 — مركز الملك عبدالعزيز للحوار الوطني (King Abdulaziz Center for National Dialogue)
  source: https://craft.group/featured_item/king-abdulaziz-center-for-national-dialogue/
  evidences: exhibition.fabrication, exhibition.lighting, exhibition.interactive_media
  ! no year
- PUB-CRAFT-W04 — معارض الملك فهد المتنقلة – روح القيادة (King Fahad Traveling Exhibitions)
  source: https://craft.group/featured_item/king-fahad-traveling-exhibitions/
  evidences: exhibition.spatial_design, exhibition.fabrication, exhibition.interactive_media, exhibition.project_logistics | end_to_end
  ! no year
- PUB-CRAFT-W05 — بيئة العرض في إثراء – Being Saudi
  source: https://craft.group/featured_item/being-saudi/
  evidences: exhibition.interactive_media
  ! no year
- PUB-CRAFT-W06 — قرية الأعشى (Alasha Village)
  source: https://craft.group/featured_item/alasha-village/
  evidences: exhibition.spatial_design, exhibition.fabrication
  ! no year
- PUB-CRAFT-W07 — مركز الرياض الخضراء التعليمي (Green Riyadh)
  source: https://craft.group/featured_item/green-riyadh/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year

### PUB-DIMPACT — Double Impact
source: https://www.doubleimpact-sa.com/ (provider_public_website)
city: Riyadh | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.fabrication, exhibition.installation, exhibition.graphic_production, exhibition.project_logistics
  ! codes not evidenced by any listed work: ['exhibition.spatial_design', 'exhibition.fabrication', 'exhibition.installation', 'exhibition.graphic_production', 'exhibition.project_logistics']
- PUB-DIMPACT-W01 — مركز نيوم للاستكشاف – سندالة (NEOM Discovery Center)
  source: https://www.doubleimpact-sa.com/projects/neom-discovery-center
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year
- PUB-DIMPACT-W02 — معرض إيماجن بيكاسو الغامر – الرياض (Imagine Picasso Immersive Exhibition)
  source: https://www.doubleimpact-sa.com/projects/imagine-picasso-immersive-exhibition
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year
- PUB-DIMPACT-W03 — معرض إيماجن مونيه – جدة (Imagine Monet)
  source: https://www.doubleimpact-sa.com/projects/imagine-monet
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year

### PUB-VISTA — Vista United
source: https://vistaunited.sa/exhibition-booth-design (provider_public_website)
city: Riyadh | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.fabrication, exhibition.installation, exhibition.graphic_production
  ! codes not evidenced by any listed work: ['exhibition.spatial_design', 'exhibition.graphic_production']
- PUB-VISTA-W01 — جناح خشبي لشركة ITCO – معرض الأخشاب السعودي، الرياض (Timber Pavilion Stand)
  source: https://vistaunited.sa/portfolio/exhibition-booths
  evidences: exhibition.fabrication
  ! no year
- PUB-VISTA-W02 — مكتب استقبال وشاشة LED لشركة ITCO (Reception Desk and LED Wall)
  source: https://vistaunited.sa/portfolio/exhibition-booths
  evidences: exhibition.fabrication
  ! no year
- PUB-VISTA-W03 — ركن قهوة في جناح Makboutique – معرض الأخشاب السعودي (Stand Coffee Bar)
  source: https://vistaunited.sa/portfolio/exhibition-booths
  evidences: exhibition.fabrication
  ! no year
- PUB-VISTA-W04 — خلفية بهو مهرجان البحر الأحمر السينمائي (Lobby Backdrop)
  source: https://vistaunited.sa/portfolio/exhibition-booths
  evidences: exhibition.installation
  ! no year

### PUB-UNITENT — Unit Enterprise
source: https://unitenterprise.co/en/exhibition-booth-design-and-build/ (provider_public_website)
city: Riyadh | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.fabrication, exhibition.installation, exhibition.lighting, exhibition.graphic_production, exhibition.project_logistics
  ! codes not evidenced by any listed work: ['exhibition.spatial_design', 'exhibition.fabrication', 'exhibition.installation', 'exhibition.lighting', 'exhibition.graphic_production', 'exhibition.project_logistics']
- PUB-UNITENT-W01 — جناح Modern Taste للمقهى (Modern Taste Café Booth)
  source: https://unitenterprise.co/en/portfolio/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year
- PUB-UNITENT-W02 — جناح Torino Elevators (Torino Elevators Booth)
  source: https://unitenterprise.co/en/portfolio/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year
- PUB-UNITENT-W03 — جناح Fanos Lighting (Fanos Lighting Booth)
  source: https://unitenterprise.co/en/portfolio/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year
- PUB-UNITENT-W04 — جناح Lavenda Oud للبيع بالتجزئة (Lavenda Oud Retail Booth)
  source: https://unitenterprise.co/en/portfolio/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year
- PUB-UNITENT-W05 — جناح Wallbox لشحن السيارات الكهربائية (Wallbox EV Charging Booth)
  source: https://unitenterprise.co/en/portfolio/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year

### PUB-HOUSECI — Cedrus International – House of Ci (سيدروس إنترناشونال دار سي)
source: https://ci.design/ksa/ (provider_public_website)
city: Riyadh | delivery_model: end_to_end | codes: exhibition.spatial_design, exhibition.curatorial, exhibition.fabrication, exhibition.installation, exhibition.lighting, exhibition.interactive_media, exhibition.exhibit_mounting, exhibition.conservation_support, exhibition.wayfinding, exhibition.graphic_production, exhibition.transport
  ! codes not evidenced by any listed work: ['exhibition.curatorial', 'exhibition.interactive_media', 'exhibition.exhibit_mounting', 'exhibition.conservation_support', 'exhibition.wayfinding', 'exhibition.graphic_production', 'exhibition.transport']
- PUB-HOUSECI-W01 — منتدى الأعمال الفرنسي السعودي – الرياض 2025 (French-Saudi Business Forum)
  source: https://ci.design/french-saudi-business-forum-riyadh-2025/
  evidences: exhibition.spatial_design, exhibition.fabrication, exhibition.installation, exhibition.lighting | end_to_end

### PUB-MIF — فكرة حديثة (Modern Idea Factory)
source: https://mif.sa/en/our-services/design-and-manufacture-of-exhibitions-and-their-pillars/ (provider_public_website)
city: Riyadh | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.fabrication
- PUB-MIF-W01 — جناح ترويجي مستوحى من خلايا النحل (Promotional Booth Design Inspired by Honeycomb Architecture)
  source: https://mif.sa/en/our-projects/promotional-booth-design/
  evidences: exhibition.spatial_design, exhibition.fabrication
  ! no year

### PUB-TOUCH — The Touch
source: https://thetouch.sa/booths-exhibition-stands/ (provider_public_website)
city: Jeddah | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.fabrication, exhibition.installation, exhibition.graphic_production, exhibition.transport
  ! codes not evidenced by any listed work: ['exhibition.spatial_design', 'exhibition.fabrication', 'exhibition.installation', 'exhibition.graphic_production', 'exhibition.transport']
- PUB-TOUCH-W01 — جناح مؤقت لهيئة التراث (Heritage Commission booth)
  source: https://thetouch.sa/permanent-exhibition-design/
  evidences: —
  ! no service codes: shown, never used as matching evidence
  ! no year

### PUB-SIMMETRICO — Simmetrico
source: https://www.simmetrico.it/ (provider_public_website)
city: Riyadh | delivery_model: unknown | codes: exhibition.spatial_design, exhibition.curatorial, exhibition.fabrication, exhibition.installation, exhibition.interactive_media
  ! codes not evidenced by any listed work: ['exhibition.curatorial', 'exhibition.fabrication', 'exhibition.installation', 'exhibition.interactive_media']
- PUB-SIMMETRICO-W01 — تجربة الدرعية – سيتي سكيب 2024 (Diriyah Experience)
  source: https://www.simmetrico.it/project/diriyah-experience/
  evidences: exhibition.spatial_design

## Sign-off (review.json)
- no review.json: not reviewed yet
- undecided records: 31

Blocking problems: no
Ready for promotion: no (promotion stays a manual step)
