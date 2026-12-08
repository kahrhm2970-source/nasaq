# عقد البيانات: المنفّذ وترحيل v1.1 ← v1.2 (مقترح)

آخر تحديث: 2026-12-07.

المرجع الأصلي وثيقة العقد v1.1 (PDF من الفريق، غير مضمَّنة في هذه النسخة). ملف JSON Schema للعقد **لم يصل** ولم يُعَد توليده بالتخمين. "العقد القابل للتنفيذ" في هذه النسخة ثلاثة ملفات تُشغَّل في الاختبارات:

| الملف | ما يحكمه |
|---|---|
| `data/catalog/services.json` | أكواد الخدمات وتسمياتها وحالتها والأسماء البديلة (يُقرأ عبر `nasaq_contract/catalog.py`) |
| `backend/app/db/schema.sql` | الجداول والقيود (`CHECK`) لمخطط القاعدة v2 |
| `nasaq_contract/validation.py` | فحص نتيجة المطابقة دلاليًا قبل حفظها: القيم المسموحة، وملكية الأدلة، ومنع ترشيح أساسي بقيد فاشل، ووسم البيانات الافتراضية |

JSON Schema الرسمي لـv1.2 لم يُكتب بعد، وهو بند مفتوح في خارطة الطريق. الإصدار "v1.2" في هذه الوثيقة **مقترح** يحتاج اعتماد الفريق.

## 1. كتالوج الخدمات

`catalog_version: "1.2-proposed"` — 31 كودًا:

| الحالة | العدد | المعنى |
|---|---|---|
| `approved` | 24 | مستخرجة من دليل البيانات v1.1 (12 فيلم + 12 معرض) |
| `proposed_extension` | 7 | heritage.restoration، heritage.conservation، music.production، music.recording، music.mixing_mastering، theatre.scenic_design، theatre.scenic_fabrication. مقترحة مع حزمة المصادر العامة، وتعمل في المطابقة، لكنها تحتاج اعتماد الفريق قبل اعتبارها جزءًا من العقد |
| `legacy_synthetic` | 2 | `production.film` و`exhibition.production`: أكواد شاملة قديمة في بيانات الاختبار. تبقى في القاعدة للتوافق، لكن **لا تُعرض على الوكيل** وتشغيل مشروع يعتمدها يعيد `409 legacy_service_code` |

الأسماء البديلة تُحل **عند البذر والترحيل فقط**، ولا تُقبل في API:

| قديم | معتمد |
|---|---|
| `editing.film` | `film.editing` |
| `scriptwriting.film` | `film.scriptwriting` |
| `exhibition.design` | `exhibition.spatial_design` |

## 2. جدول الترحيل v1.1 ← v1.2 (مقترح)

| الموضع | v1.1 (قبل) | v1.2 مقترح (المنفّذ الآن) | السبب |
|---|---|---|---|
| مسار المطابقة | `mode_matching` يرسله المستخدم، والتشغيل يُرفض بدونه (`mode_not_set`) | `mode_matching` **مخرَج** يحدده الوكيل. إرساله في الاعتماد يعيد `422 mode_not_user_selectable` | P0.2: الوكيل يختار الاستراتيجية |
| تفضيل التنفيذ | `delivery_preference` إلزامي | `user_delivery_preference`: `end_to_end` \| `specialists` \| `null`. يُضبط فقط إن صرّح به المستخدم، وعندها يكون ملزمًا | لا نفرض على المستخدم سؤالًا لا يعرف جوابه |
| نتيجة المطابقة | `contract_version: "1.1"` | `contract_version: "1.2-proposed"` وكائن `strategy` جديد (انظر 3). المدقق يقبل الإصدارين | شفافية قرار الوكيل |
| `matching_mode` في النتيجة | إلزامي دائمًا | `null` مسموح عندما `run_status ∈ {needs_input, failed}` ولا توجد ترشيحات | لا نخترع مسارًا لتشغيل لم يكتمل |
| `is_synthetic_demo` | ثابت `true` أو مستنتج من اسم الملف | لكل سجل (مزود، عمل، ترشيح). علم النتيجة = أي ترشيح افتراضي | فصل الافتراضي عن العام |
| مصدر السجل | — | `data_source` (`synthetic_fixture` \| `public_source`)، `source_url`، `verification` (`self_reported`) على الترشيح، و`evidence_provenance` لكل دليل | P0.3/P0.4 |
| المزود | — | `provider_type`، `price_status`، `availability_status` | السعر والتوفر قد يكونان غير معروفين صراحة |
| العمل السابق | `delivery`: `end_to_end` \| `specialist` | يضاف `unknown`، و`scope_ar`، والمصدر | لا نفترض تنفيذًا متكاملًا غير مثبت |
| الكتالوج | 24 كودًا + أسماء بديلة متفرقة في الكود | ملف واحد بحالات (القسم 1) + `GET /api/catalog` | مصدر واحد |
| `technical_fit_score` | 0–100 | بلا تغيير. تعرضه الواجهة "/ 100" مع تنبيه أنه ليس احتمالًا | — |

## 3. شكل نتيجة المطابقة (مستخرج من تشغيل فعلي بنموذج وهمي)

```jsonc
{
  "contract_version": "1.2-proposed",
  "run_id": "RUN-…", "project_id": "PRJ-…",
  "status_run": "completed | partial_results | no_suitable_match | needs_input | failed",
  "mode_matching": "level_project | level_service | null",
  "is_simulated": false,            // true إذا نُفذ بنموذج وهمي
  "is_synthetic_demo": true,        // أي ترشيح من بيانات افتراضية
  "stop_reason_ar": "…",
  "confirmed_requirements": [], "constraints_and_evidence": [],
  "strategy": {
    "user_delivery_preference": null,                       // أو end_to_end | specialists
    "agent_selected_strategy": "project_level | service_level", // الاختيار الأول
    "strategy_source": "agent | user_preference",
    "strategies_tried": ["project_level", "service_level"],
    "replanned": true,
    "max_strategies": 2, "max_tool_calls_per_strategy": 8,
    "agent_explanations": [         // نص يكتبه النموذج: غير متحقق منه، ≤ 280 حرفًا، ويُعرض موسومًا بذلك
      {"step": "select_matching_strategy | switch_strategy | finish_matching", "text_ar": "…"}
    ]
  },
  "recommendations": [{
    "provider_id": "…", "name": "…", "provider_type": "…",
    "delivery_model": "end_to_end | specialist",
    "recommendation_type": "primary | alternative",
    "target_service_code": "heritage.restoration | null",   // null في level_project
    "covered_service_codes": [], "gap_service_codes": [],
    "technical_fit_score": 0-100, "score_criteria": [],
    "reasons": [], "tradeoffs": [], "difference_note": "… | null",
    "price": "…", "availability": "…",
    "constraint_checks": {"budget|availability|city|deadline|provider_type": {"status": "met|failed|unknown", "note": "…"}},
    "constraint_values": {"price_status": "quote_required", "availability_status": "…", "…": "…"},
    "refs_evidence": ["PF-…"],
    "portfolio_evidence": [{"id": "…", "title": "…", "year": 2024, "delivery": "end_to_end|specialist|unknown",
                            "service_codes": [], "scope_ar": "…", "is_synthetic_demo": false,
                            "source_url": "https://…", "verification": "self_reported"}],
    "is_simulated": false, "is_synthetic_demo": false, "data_source": "public_source",
    "source_url": "https://…", "verification": "self_reported"
  }],
  "events": [{"run_id": "…", "sequence": 1,
              "event_type": "plan | tool_call | search_revised | evaluate | replan | finish",
              "tool_name": "select_matching_strategy", "summary_ar": "…", "reason_summary_ar": "…",
              "status": "completed | failed | waiting", "is_simulated": false, "timestamp": "…"}]
}
```

حقول النطاق في النتيجة (2026-12-08)، تُنسخ من المشروع المحفوظ فلا يخفي أي ترشيح جزءًا من الطلب:

```jsonc
"unmapped_requirements": [{"text": "تسويق", "status": "not_searched"}],   // طلبات خارج الكتالوج وقرار المستخدم
"required_provider_type": "freelancer | company | null",                 // شرط صريح من المستخدم
"clarifying_question": "… | null"                                        // سؤال الوكيل عند التحليل
```

### دلالة القيود

| القيد | `met` | `failed` | `unknown` |
|---|---|---|---|
| `city` | المزود يعلن تغطية مدينة المشروع، أو مقره فيها (دليل قرب مقر، والملاحظة تقول ذلك، وليس إثبات تنفيذ ميداني) | المزود يعلن قائمة مدن لا تشمل مدينة المشروع (القائمة المعلنة تُعد كاملة) | لا قائمة تغطية والمقر مختلف أو مجهول، أو مدينة المشروع غير محددة. نقص البيانات ليس استبعادًا |
| `provider_type` (يظهر فقط حين يشترطه المستخدم) | النوع المسجل يطابق الشرط | النوع المسجل مختلف | النوع غير مسجل في الدليل |
| `deadline` | مدة التنفيذ المسجلة ≤ `deadline_days` | أكبر منها | إحداهما مجهولة. `deadline_days` نافذة التنفيذ بعد البدء، ولا يُضاف إليها انتظار البدء |
| `availability` | «متاح من» ≤ موعد البدء: توفر مبدئي مسجل، لا حجز | بعد موعد البدء | لا بيانات توفر أو لا يوم بدء |

أي `failed` يستبعد المزود من البحث والترتيب، ولا يظهر في ترشيح أساسي. `unknown` لا يستبعد، ويظهر تحفظًا في البطاقة.

`provider_type` قيد منفصل عن `user_delivery_preference`: تفضيل `specialists` يعني خيارًا لكل خدمة، ولا يعني «ممارسًا مستقلًا». يُحفظ الشرط فقط حين يجد الخادم كلمات المستخدم التي تنص عليه (`required_provider_type_quote`) في الوصف حرفيًا، وإلا يُسقط ويُطرح سؤال توضيح. يستطيع المستخدم إزالته أو تغييره عند الاعتماد (`required_provider_type` في `PUT …/requirements`).

### الطلبات خارج الكتالوج

يحفظ التحليل كل طلب لا رمز له في الكتالوج في `projects.unmapped_requirements_json` بحالة `open`. لا يقبل `PUT /api/projects/{id}/requirements` الاعتماد ما دام فيه طلب `open` إلا مع `"unmapped_decision": "search_supported_only"`، فتصير الحالة `not_searched`، وهو قرار محفوظ. البديل أن يعدّل المستخدم الوصف ويعيد التحليل.

`GET /api/matching-runs/{id}` يعيد هذا الكائن داخل `result`، مع `run_id` و`status_run` و`mode_matching` و`events` في المستوى الأعلى.

سبب الاختيار في الأحداث (`reason_summary_ar`) يبقى جملة ثابتة يختار النموذج نوعها من قائمة مغلقة، أما `agent_explanations` فنص حر يكتبه النموذج. يُطبَّع الأخير (مسافات، وحد 280 حرفًا)، وأي قيمة غير نصية تُفشل التشغيل. النموذج الوهمي لا يكتب شرحًا.

أدوات الوكيل المسموحة: `select_matching_strategy`، و`switch_strategy`، و`search_providers`، و`rank_candidates`، و`inspect_provider`، و`finish_matching`.

## 4. البيانات وحالتها

| المصدر | العدد | الحالة |
|---|---|---|
| `matching/fixtures/demo_data.json` | 9 مزودين، 3 مشاريع | افتراضي (`synthetic_fixture`) |
| بيانات العرض (`add_showcase_data`) | 8 مزودين (`DEMO-*`)، 16 عملًا | افتراضي، لسيناريو فيلم الأكشن |
| `data/public_sources/nasaq_data_v1/` | 12 مزودًا (`PUB-*`)، 17 عملًا | مصادر عامة، `self_reported`، بلا أسعار أو توفر أو بيانات تواصل |
| `data/staging/*` | دفعتان: 14 مزودًا و29 عملًا | مصادر عامة بانتظار مراجعة بشرية، **غير مستوردة** |

فحص الحزمة العامة (`public_import.validate_bundle`) يرفض الحقول خارج القائمة المسموحة (بما فيها حقول التواصل)، والمعرفات التي لا تبدأ بـ`PUB-`، والأكواد خارج الكتالوج، والأعمال المنسوبة لمزود غير موجود، وأي سجل بلا مصدر `https` أو بغير `self_reported`، وأي تعارض بين `services.json` في الحزمة وكتالوج المستودع. عند الاستيراد: `delivered_end_to_end: false` يُسجل `unknown`، وتبقى حقول السعر والتوفر `NULL`.

### الدفعات المرحلية (`data/staging/<batch_id>/`)

دفعات جديدة من مصادر عامة تُكتب أولًا في `data/staging/<batch_id>/` **بنفس الملفات الأربعة ونفس الحقول** أعلاه، لذا يطبق عليها `validate_bundle` و`import_bundle` دون تعديل. إضافات مسموحة لا يقرؤها الاستيراد:

| الموضع | الإضافة |
|---|---|
| `provenance.json` لكل سجل | `retrieved` (تاريخ القراءة `YYYY-MM-DD`)، و`year` (رقم، عند نشره)، و`source_type` ∈ `provider_public_website` \| `client_public_page` \| `official_public_page` |
| مجلد الدفعة | `README.md` (وصف ونقاط شك)، و`REVIEW_REPORT.md` (ناتج أمر المراجعة)، و`review.json` اختياري: `{"reviewer", "date", "decisions": {id: approve \| reject \| needs_changes}}` |

`python -m backend.app.db.review_bundle data/staging/<batch_id>` يفحص الدفعة ولا يكتب شيئًا، ويرفض أيضًا بيانات التواصل في حقول الأعمال والمصادر التي لا يغطيها `validate_bundle`. الترقية إلى القاعدة أو إلى حزمة جديدة (`nasaq_data_v2`) يدوية بعد المراجعة، ولا تغيّر `DEFAULT_BUNDLE`. انظر [DATA_COLLECTION.md](DATA_COLLECTION.md).

| الدفعة | العدد | الحالة |
|---|---|---|
| `data/staging/exhibitions_2026-12-07/` | 8 مزودين، 23 عملًا (معارض) | تجتاز الفحص؛ غير مراجَعة وغير مستوردة |

## 5. ترحيل القاعدة

`ensure_demo_db` (يُستدعى عند الإقلاع وفي أمر البذر) يرحّل قاعدة v1 في مكانها: يضيف الأعمدة الناقصة (ومنها في 2026-12-08: `required_provider_type` و`required_provider_type_quote` و`unmapped_requirements_json` و`clarifying_question` في `projects`)، ويعيد بناء `requirements_project` إن كان ينقصها `evidence_quote`، ويبذر الكتالوج، ويحوّل الأكواد البديلة إلى المعتمدة، ويسجل `schema_version = 2` في `schema_meta`. الترحيل لا يحذف صفوفًا، ويمكن تشغيله مرتين. يغطيه الاختبار `test_v1_database_is_migrated_in_place_without_losing_rows` على نسخة من المخطط الأصلي (`backend/tests/fixtures/schema_v1.sql`).

## أخطاء API

كل خطأ بالشكل `{"error": {"code": "…", "message": "…"}}` دون traceback أو نص خام من مزود النموذج.

| HTTP | الرمز | متى |
|---|---|---|
| 404 | `project_not_found`، `run_not_found` | معرّف غير موجود |
| 409 | `requirements_not_confirmed` | تشغيل قبل اعتماد أي خدمة |
| 409 | `legacy_service_code` | مشروع قديم يعتمد كودًا شاملًا قديمًا |
| 409 | `unmapped_requirements_pending` | اعتماد دون قرار بشأن طلبات خارج الكتالوج. `details` تسرد الطلبات |
| 422 | `invalid_input` | جسم طلب غير صالح (وصف فارغ أو أطول من 2000 حرف، أو ميزانية سالبة…) |
| 422 | `unknown_service_code`، `invalid_state`، `inactive_requirement` | اعتماد بكود أو حالة غير صالحين |
| 422 | `mode_not_user_selectable` | محاولة فرض مسار المطابقة |
| 502 | `agent_analysis_failed` | فشل النموذج أو مخرجات غير صالحة أثناء التحليل |
| 503 | `agent_not_configured` | لا يوجد `OPENAI_API_KEY` |
| 500 | `catalog_out_of_sync`، `contract_validation_failed`، `agent_failed`، `internal_error` | أخطاء داخلية. تُسجل في السجل دون تفاصيل للعميل |

فشل النموذج **أثناء المطابقة** لا يعيد خطأ HTTP، بل نتيجة محفوظة `status_run = failed` بلا ترشيحات.
