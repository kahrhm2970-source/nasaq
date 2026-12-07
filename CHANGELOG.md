# سجل التغييرات

## [data-collection-exhibitions] — 2026-12-07

خطوة جمع بيانات عامة دون اتصال بمراجعة بشرية، بدل الكشط الحي أثناء الطلب. التفاصيل في [docs/DATA_COLLECTION.md](docs/DATA_COLLECTION.md).

- `python -m backend.app.db.review_bundle <batch>`: تقرير مراجعة لا يكتب شيئًا. يشغّل `validate_bundle`، ويفحص بيانات التواصل في كل الملفات، ويكشف التصادم مع الحزمة العامة والقاعدة (معرف، اسم، نطاق) والتكرار داخل الدفعة، ويعرض كل سجل بمصدره وأكواده، وينبه للأدلة الضعيفة، ويقرأ `review.json` الاختياري (مراجع، تاريخ، قرار لكل سجل).
- `data/staging/exhibitions_2026-12-07/`: أول دفعة مرحلية، 8 شركات معارض في السعودية و23 عملًا من مواقعها. تجتاز `validate_bundle`، **غير مراجَعة وغير مستوردة**. `nasaq_data_v1` وإعدادات البذر الافتراضية لم تتغير.
- 12 اختبارًا جديدًا دون شبكة. قسم "الدفعات المرحلية" في `docs/DATA_CONTRACT.md`.

## [mvp-handoff-p0] — 2026-12-07

تهيئة المشروع للتسليم إلى صندوق التنمية الثقافي وفق بنود P0 في وثيقة السياق الهندسي. مراجعة الحالة السابقة في [docs/AUDIT_2026-12-07.md](docs/AUDIT_2026-12-07.md).

### P0.1 لا بديل صامت

- أُزيل مسار القواعد (`agent/analyzer.py` و`policy.py` و`runtime.py` و`stub_tools.py` و`tool_registry.py` و`prompts.py` و`run_demo.py`، و`matching/agent_adapters.py` و`run_demo.py`، و`backend/app/contracts/validators.py`) مع اختباراته.
- غياب المفتاح يعيد `503 agent_not_configured`، وفشل التحليل `502 agent_analysis_failed` دون نص خام. فشل المطابقة يُحفظ تشغيلًا `failed`. معالج عام يعيد `500 internal_error` دون traceback.
- مهلة قابلة للضبط `OPENAI_TIMEOUT_SECONDS` وإعادة محاولة محدودة `OPENAI_MAX_RETRIES` للأخطاء العابرة فقط.
- `GET /api/health` يعرض جاهزية الوكيل.

### P0.2 الوكيل يختار الاستراتيجية

- أداتان جديدتان: `select_matching_strategy` و`switch_strategy`. إعادة تخطيط واحدة كحد أقصى، فقط دون تفضيل صريح من المستخدم.
- `user_delivery_preference` لا يُضبط إلا إن صرّح به المستخدم، وعندها يكون ملزمًا. `mode_matching` لم يعد مدخلًا (`422 mode_not_user_selectable`).
- كائن `strategy` في النتيجة، و`contract_version: "1.2-proposed"`.
- الواجهة: أُزيل زر اختيار المسار، وأضيفت بطاقة استراتيجية الوكيل، وتسمية "الأقرب لخدمة X"، وحالة فشل مع زر إعادة المحاولة.

### P0.3 كتالوج ومصدر موحدان

- `data/catalog/services.json` مصدر وحيد (24 معتمدًا + 7 مقترحة + 2 قديمة موسومة) عبر `nasaq_contract/catalog.py` و`GET /api/catalog`. الواجهة لم تعد تحمل قائمة ثابتة.
- `is_synthetic_demo` و`source_kind` و`source_url` و`verification` لكل مزود وعمل وترشيح، وشارة المصدر في الواجهة.
- التحليل لم يعد يضيف أكواد خدمات إلى القاعدة.

### P0.4 المخطط والبيانات

- مخطط v2: `provider_type` و`price_status` و`availability_status` وحقول المصدر، و`scope_ar` للأعمال، و`delivery = unknown`، وجدول `schema_meta`. ترحيل إضافي آمن لقواعد v1.
- `data/public_sources/nasaq_data_v1/` (12 مزودًا و17 عملًا) مع `public_import.py` الذي يفحص الحزمة قبل الاستيراد.
- أمر موحد: `python -m backend.app.db.seed [--reset] [--dataset synthetic|public|all] [--validate-only]`.

### P0.5 محرك المطابقة

- تكافؤ صريح لأنواع المشاريع (`PROJECT_TYPE_EQUIVALENTS`).
- سياسة `general_v1` للقطاعات خارج الفيلم والمعرض بدل استخدام `documentary_v1` لكل شيء.
- الأعمال بلا أكواد خدمات لا تُعد دليلًا.

### بعد الاختبار الحي

- الاقتراحات الإضافية: خطوة الاقتراحات المخصصة تكمل القائمة حتى الحد بدل الاكتفاء باقتراح واحد من التحليل الأول (لم يُختبر حيًا).
- شرح الوكيل بكلماته: حقل `explanation_ar` في أدوات اختيار الاستراتيجية وتغييرها، يُحفظ في `strategy.agent_explanations` ويُعرض في الواجهة موسومًا بأنه نص مولَّد وغير متحقق منه (لم يُختبر حيًا).
- الاعتماد الافتراضي في الواجهة: الخدمات التي ذكرها المستخدم محددة تلقائيًا، واقتراحات الوكيل غير محددة.

### P0.6 التوثيق والتشغيل

- README جديد، و`docs/ARCHITECTURE.md`، و`docs/DATA_CONTRACT.md`، و`docs/TEST_RESULTS.md`، و`docs/LIMITATIONS_AND_ROADMAP.md`، و`DEMO.md`.
- `.env.example` بكل المتغيرات دون قيم سرية. `Dockerfile` ينسخ `data/` ويشغّل البذر قبل الخادم (البناء لم يُجرَّب).
- اختبارات معاد كتابتها لسيناريوهات P0: 126 اختبارًا ناجحًا و681 اختبارًا فرعيًا، دون مفتاح.

### غير منفذ في هذه الجولة

اختبار حي لاختيار الوكيل للاستراتيجية وإعادة التخطيط (نجح اختبار حي واحد لسيناريو المونتاج بتفضيل صريح، انظر TEST_RESULTS)، وJSON Schema رسمي، وبناء Docker ونشره، واختبارات الواجهة الآلية. التفاصيل في [docs/LIMITATIONS_AND_ROADMAP.md](docs/LIMITATIONS_AND_ROADMAP.md).
