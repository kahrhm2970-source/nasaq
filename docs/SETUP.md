# دليل التشغيل والتطوير

خطوات تشغيل نسق من نسخة نظيفة، وإعداده، وتنظيم المستودع. التعريف بالمشروع في [README](../README.md)، ولمن يطّلع عليه أول مرة [START_HERE.md](../START_HERE.md).

الأوامر كلها تُشغَّل من جذر المستودع.

## المتطلبات

- Python 3.10+ (اختُبر على 3.12)
- Node.js 20+ للواجهة فقط (بُنيت محليًا على 26.14، وصورة Docker تستخدم 22)
- مفتاح OpenAI API **خاص بالجهة المشغِّلة** للتحليل والمطابقة. لا يُسلَّم مع المشروع أي مفتاح. **بدونه** يعمل الخادم والواجهة، لكن التحليل والمطابقة يعيدان `503 agent_not_configured`. لا يوجد بديل قواعد صامت، ولا يُستخدم نموذج وهمي خارج الاختبارات.

## التشغيل من نسخة نظيفة

من جذر المستودع:

```sh
python -m venv .venv
. .venv/bin/activate              # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt pytest httpx
```

**1) بناء قاعدة العرض** (بيانات افتراضية + مصادر عامة، ويمكن إعادة تشغيل الأمر دون تكرار السجلات):

```sh
python -m backend.app.db.seed --reset --dataset all
python -m backend.app.db.seed --validate-only       # فحص الحزمة والقاعدة دون كتابة
```

`--reset` لا يعمل إلا على ملف يحتوي اسمه كلمة `demo`. خيار `--dataset` يقبل `synthetic` أو `public` أو `all`.

**2) متغيرات البيئة**: الأسماء والقيم الافتراضية في [.env.example](../.env.example). عرّف المفتاح في بيئة الطرفية فقط، ولا تحفظه في ملف داخل المستودع.

| المتغير | الافتراضي | الوظيفة |
|---|---|---|
| `OPENAI_API_KEY` | — | يفعّل الوكيل الحي |
| `OPENAI_MODEL` | `gpt-4.1-mini` | النموذج |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | عنوان خدمة متوافقة مع واجهة OpenAI (انظر «تشغيل الوكيل بغير OpenAI») |
| `OPENAI_TIMEOUT_SECONDS` | `30` (5–120) | مهلة كل طلب |
| `OPENAI_MAX_RETRIES` | `1` (0–3) | إعادة المحاولة للأخطاء العابرة فقط (انقطاع، 408، 409، 429، 5xx) |
| `CULTURAMATCH_DB` | `backend/demo_culturamatch.sqlite` | مسار القاعدة |
| `CORS_ORIGINS` | `http://localhost:5173` | أصول الواجهة المسموحة |

**3) الخادم**:

```sh
python -m uvicorn backend.app.main:app --port 8000
```

يتحقق الخادم من القاعدة عند الإقلاع ويرحّلها إضافيًا إن كانت بالمخطط القديم. توثيق API متاح على `http://127.0.0.1:8000/docs`، ويعرض `GET /api/health` جاهزية الوكيل.

**4) الواجهة** (طرفية ثانية):

```sh
cd frontend
npm ci
npm run dev        # أو npm run build ليقدّمها FastAPI من frontend/dist
```

**5) الاختبارات** (لا تحتاج مفتاحًا، وكل اختبار يحقن نموذجًا وهميًا صراحة):

```sh
python -m pytest -q
```

**6) تجربة الوكيل الحي من سطر الأوامر** (يتطلب `OPENAI_API_KEY`، ويطلب اعتمادك قبل المطابقة):

```sh
python -m agent.demo --scope editing
```

**7) تقييم الوكيل الحي** على 20 مشروعًا ثقافيًا بتوقعات مكتوبة يصححها الكود (التفاصيل في [docs/TEST_RESULTS.md](TEST_RESULTS.md#تقييم-الوكيل-الحي-التحليل)):

```sh
python -m agent.evaluate --repeat 3      # أو على ويندوز: .\scripts\run_agent_eval.ps1 -Repeat 3
```

السكربت `scripts/run_agent_eval.ps1` يقرأ المفتاح مخفيًا ويحذفه من الجلسة بعد التشغيل، والنتائج تُحفظ في `eval_results/`. التحليلات تُرسل أربعًا في وقت واحد افتراضيًا (`--workers`)، و`--quick` يشغّل 13 حالة فقط للتحقق السريع من تعديل، ولا يغني عن التشغيل الكامل قبل إعلان نتيجة.

سيناريوهات العرض أمام الصندوق في [DEMO.md](../DEMO.md).

## تشغيل الوكيل بغير OpenAI

الوكيل يحتاج نموذجًا لغويًا دائمًا، فلا تحليل دونه. لكنه لا يشترط OpenAI: يكفي أي خدمة تقدّم واجهة Chat Completions المتوافقة مع OpenAI، سحابية أو على خوادم الجهة نفسها (مثل vLLM أو Ollama)، بثلاثة متغيرات:

```sh
OPENAI_BASE_URL=http://localhost:8000/v1   # عنوان الخدمة (https، أو http على الجهاز نفسه فقط)
OPENAI_MODEL=<اسم النموذج في تلك الخدمة>
OPENAI_API_KEY=<مفتاح الخدمة، أو أي قيمة إن كانت لا تطلب مفتاحًا>
```

- **شروط النموذج:** يجب أن يدعم استدعاء الأدوات (`tools` مع `tool_choice: required`) والمخرجات المنظمة (`response_format` من نوع `json_schema` مع `strict`). النموذج الذي لا يدعمها يفشل بخطأ واضح، ولا يتحول النظام إلى قواعد ثابتة.
- **المصادقة:** يُرسل المفتاح بصيغة `Authorization: Bearer`. الخدمات التي تطلب ترويسة أخرى تحتاج تعديلًا في `agent/model.py`.
- **لم يُختبر** إلا مع OpenAI (`gpt-4.1-mini`). قبل اعتماد نموذج آخر، شغّل عليه تقييم الوكيل (الخطوة 7) وقارن نتيجته بنتائج `docs/TEST_RESULTS.md`.
- لا يُقبل `http` إلا لخادم على الجهاز نفسه (`localhost`)، حتى لا يُرسل المفتاح دون تشفير.

## واجهة API

| الطلب | الوظيفة |
|---|---|
| `GET /api/health` | حالة الخادم وجاهزية الوكيل `{ready, simulated}` |
| `GET /api/catalog` | كتالوج الخدمات المعتمد والمقترح (المصدر الوحيد للواجهة) |
| `POST /api/projects/analyze` | تحليل الوصف بالوكيل وحفظ الاحتياجات المقترحة |
| `PUT /api/projects/{id}/requirements` | اعتماد المستخدم للاحتياجات (لا يقبل `mode_matching`) |
| `POST /api/projects/{id}/match` | تشغيل الوكيل والمطابقة (متزامن) |
| `GET /api/matching-runs/{run_id}` | قراءة النتيجة والاستراتيجية والأحداث |

رموز الأخطاء موثقة في [docs/DATA_CONTRACT.md](DATA_CONTRACT.md#أخطاء-api).

## تنظيم المستودع

```text
agent/            وكيل LLM: التحليل، واختيار الاستراتيجية، وحلقة الأدوات (service.py)، وعميل OpenAI (model.py)، وعرض سطر الأوامر (demo.py)، والتقييم الحي (evaluate.py)
matching/         محرك حتمي: الاسترجاع، والقيود، والترتيب (ranking.py)، والبدائل، والأدوات للقراءة فقط (sqlite_tools.py)
backend/app/      FastAPI، وMatchingService، وSQLite (schema.sql، database.py، seed.py، public_import.py)
nasaq_contract/   الكتالوج الموحد (catalog.py) وفحوص العقد الدلالية
data/catalog/     services.json: المصدر الوحيد لأكواد الخدمات
data/public_sources/nasaq_data_v1/   حزمة بيانات عامة مستوردة مع مصادرها
data/staging/     دفعتا بيانات عامة جديدتان بانتظار مراجعة بشرية (غير مستوردتين، انظر docs/DATA_COLLECTION.md)
data/eval/        حالات تقييم الوكيل الحي
scripts/          سكربت تشغيل التقييم الحي على ويندوز
frontend/         React + Vite، عربية RTL
docs/             المعمارية، والعقد، وجمع البيانات، ونتائج الاختبار، والحدود
```

## الوثائق

- [docs/ARCHITECTURE.md](ARCHITECTURE.md): المكونات وتدفق الطلب وحدود الوكيل.
- [docs/DATA_CONTRACT.md](DATA_CONTRACT.md): العقد المنفذ وجدول الترحيل من v1.1 إلى v1.2 المقترح.
- [docs/TEST_RESULTS.md](TEST_RESULTS.md): نتائج مؤرخة وحدود الاختبار.
- [docs/LIMITATIONS_AND_ROADMAP.md](LIMITATIONS_AND_ROADMAP.md): الحدود المعروفة وخارطة التطوير.
- [DEMO.md](../DEMO.md): سيناريوها الفيلم والمعرض.
- [docs/DATA_COLLECTION.md](DATA_COLLECTION.md): جمع البيانات العامة ومراجعتها وترقيتها.
- [CHANGELOG.md](../CHANGELOG.md): التغييرات.

## حدود المنتج والأمان

- ينتهي النطاق عند عرض الترشيحات. لا يشمل التواصل أو التفاوض أو العقود أو الدفع.
- لا يُعرض سعر أو توفر غير مسجل. يبقى القيد `unknown`، ولا تُعد الميزانية مستوفاة من سعر تقديري.
- الدرجة الفنية (من 100) ترتيب نسبي، وليست احتمال نجاح ولا ضمان تكلفة أو موعد.
- كل سجل يحمل مصدره: `synthetic_fixture` (افتراضي، ولا يُنسب إلى جهة حقيقية) أو `public_source` (رابط عام، والمعلومة `self_reported` غير موثقة).
- لا مصادقة ولا تحكم وصول. لا تُستخدم بيانات مشاريع حقيقية قبل إضافة الحماية.
- لا تُرفع مفاتيح API أو ملفات `.env` أو قواعد SQLite إلى المستودع.
