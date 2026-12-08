<div align="center">

# نَسَق | Nasaq AI

**وكيل ذكي لتخطيط المشاريع الثقافية وترشيح مقدمي الخدمات استنادًا إلى الأدلة**

*Agentic AI for Cultural Project Planning and Evidence-Based Matching*

![Stage](https://img.shields.io/badge/Stage-Prototype-orange)
![AI](https://img.shields.io/badge/AI-Agentic%20AI-blue)
![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)
![Language](https://img.shields.io/badge/Language-Arabic-green)

AgentX 2026 · Culture & Heritage in AI

</div>

## نبذة عن المشروع

نسق نموذج أولي لمنصة ذكية تساعد أصحاب المشاريع الثقافية على تحويل أفكارهم واحتياجاتهم إلى نطاق عمل واضح وقابل للمراجعة، ثم ترشيح مقدمي الخدمات المناسبين وفق تخصصاتهم وأعمالهم السابقة وقيود المشروع، مع توضيح أسباب الترشيح والأدلة الداعمة وحدودها.

يهدف المشروع إلى تقليل الجهد المبذول في البحث عن مقدمي الخدمات ودعم اتخاذ القرار، مع إبقاء اعتماد المتطلبات والاختيار النهائي بيد المستخدم.

## واجهة المستخدم

<table>
  <tr>
    <td align="center" valign="top" width="33%"><b>١. وصف المشروع</b><br><br><img src="docs/images/ui-1-description.png" width="250" alt="وصف المشروع"></td>
    <td align="center" valign="top" width="33%"><b>٢. مراجعة الاحتياجات</b><br><br><img src="docs/images/ui-2-review.png" width="250" alt="مراجعة الاحتياجات"></td>
    <td align="center" valign="top" width="33%"><b>٣. الترشيح وأدلته</b><br><br><img src="docs/images/ui-3-results.png" width="250" alt="الترشيح وأدلته"></td>
  </tr>
</table>

لقطات من تشغيل فعلي بنموذج لغوي على مثال «فيلم أكشن في جدة» من أمثلة الواجهة. أسماء المزودين في اللقطات من البيانات التجريبية.

## المشكلة

- صعوبة تحديد جميع الخدمات والتخصصات اللازمة لتنفيذ المشروع الثقافي.
- تشتت معلومات مقدمي الخدمات والأعمال السابقة وصعوبة المقارنة بينها.
- الاعتماد على العلاقات الشخصية بدلًا من آلية بحث ومطابقة منظمة.
- عدم وضوح مدى ملاءمة المرشحين لقيود المشروع.

## آلية العمل

1. **فهم المشروع:** يحلل الوكيل وصف المشروع باللغة العربية ويستخرج الاحتياجات والقيود.
2. **تحديد النطاق:** يقترح الخدمات الأساسية والمساندة، ويميز بين المتطلبات القائمة والمستبعدة والمنجزة، ويتيح مراجعة النطاق قبل البحث.
3. **اختيار مسار المطابقة:** يبحث عن مزود متكامل أو مجموعة مزودين متخصصين بحسب النطاق وتفضيلات المستخدم.
4. **الترشيح والترتيب:** يقارن محرك المطابقة الخدمات والأعمال السابقة والقيود المتاحة.
5. **تفسير النتائج:** يعرض أسباب الترشيح والأدلة والبدائل والفجوات والمعلومات غير المحسومة.

## معمارية النظام

```mermaid
flowchart TD
    U["المستخدم"] --> UI["واجهة المستخدم"]
    UI --> API["FastAPI Backend"]
    API --> A["AI Agent"]
    A --> R["تحليل الاحتياجات وإدارة النطاق"]
    R --> M["Matching Engine"]
    M --> D[("Services / Providers / Portfolios")]
    D --> M
    M --> A
    A --> API
    API --> UI
```

| المكوّن | المسؤولية |
|---|---|
| واجهة المستخدم | إدخال وصف المشروع ومراجعة الاحتياجات وعرض الترشيحات |
| Backend | إدارة الطلبات وتنسيق تدفق البيانات |
| AI Agent | فهم السياق والاستنتاج واختيار مسار البحث واستدعاء الأدوات |
| Matching Engine | مقارنة المرشحين وترتيبهم وفق معايير محددة |
| Data Layer | كتالوج الخدمات ومقدمو الخدمات والأعمال السابقة |

يفصل التصميم بين الاستدلال اللغوي للوكيل ومنطق المطابقة القابل للفحص؛ فلا يعتمد ترتيب المرشحين على التقدير الحر للنموذج اللغوي وحده.

## مسارات المطابقة

| المسار | الغرض |
|---|---|
| Project-level matching | البحث عن مزود قادر على تغطية نطاق المشروع |
| Service-level matching | ترشيح مزودين متخصصين لكل خدمة مطلوبة |

تُراعى القيود المتاحة مثل الميزانية والموقع والموعد والتوفر، ونوع المزود إن اشترطه المستخدم. عند غياب دليل كافٍ، تبقى المعلومة غير محسومة بدل افتراض تحققها.

## القطاعات الثقافية

صُمم نسق ليكون قابلًا للتوسع عبر القطاعات الثقافية، ومنها الأفلام والفنون البصرية والمعارض والموسيقى والمسرح والتراث. تغطية البيانات الحالية تجريبية وغير متساوية بين القطاعات؛ وبعض الخدمات والقطاعات امتدادات مقترحة وليست تغطية إنتاجية مكتملة.

## جرّب المشروع

يحتاج التشغيل إلى Python 3.10 أو أحدث، وNode.js 20 أو أحدث، ومفتاح لنموذج لغوي يدعم واجهة OpenAI. لا يُرفق بالمستودع أي مفتاح، ودونه تعمل الواجهة لكن التحليل والمطابقة لا يعملان.

```sh
python -m venv .venv
. .venv/bin/activate                              # على ويندوز: .venv\Scripts\activate
pip install -r requirements.txt
python -m backend.app.db.seed --reset --dataset all
export OPENAI_API_KEY="<مفتاحك>"                  # على ويندوز: $env:OPENAI_API_KEY = "<مفتاحك>"
python -m uvicorn backend.app.main:app --port 8000
```

ثم شغّل الواجهة في طرفية ثانية، وافتح `http://localhost:5173`:

```sh
cd frontend
npm ci
npm run dev
```

تحتوي الواجهة على أمثلة جاهزة للتجربة، منها فيلم ومعرض. الاختبارات (`python -m pytest -q`) لا تحتاج مفتاحًا. الخيارات الكاملة، ومنها تشغيل الوكيل بنماذج غير OpenAI، في [دليل التشغيل والتطوير](docs/SETUP.md).

## حالة المشروع والتحقق

المشروع نموذج أولي قابل للدراسة والتطوير، وليس منصة إنتاجية مكتملة. حتى 8 ديسمبر 2026:

- تجتاز النسخة الحالية 203 اختبارات آلية و196 اختبارًا فرعيًا.
- نجح بناء الواجهة وفحص تقديمها عبر الخادم.
- وُثقت ثلاث تجارب باستخدام نموذج لغوي فعلي، شملت حالات أفلام ومعرضًا بأربع خدمات.
- يضم الكتالوج 24 خدمة معتمدة داخليًا و7 امتدادات مقترحة.

هذه النتائج تصف النسخة الحالية، ولا تمثل تحققًا ميدانيًا للأثر أو ضمانًا لجودة جميع الترشيحات.

## الوثائق

| الملف | المحتوى |
|---|---|
| [START_HERE.md](START_HERE.md) | مدخل سريع لمن يطّلع على المشروع أول مرة |
| [docs/SETUP.md](docs/SETUP.md) | التشغيل والإعداد وواجهة API وتنظيم المستودع |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | المكونات وتدفق الطلب وحدود الوكيل |
| [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) | نتائج الاختبارات المؤرخة وحدودها |
| [docs/LIMITATIONS_AND_ROADMAP.md](docs/LIMITATIONS_AND_ROADMAP.md) | الحدود المعروفة وخارطة التطوير |
| [DEMO.md](DEMO.md) | سيناريوهات عرض جاهزة |

لا ترفع مفاتيح API أو بيانات الاعتماد إلى المستودع.

## الحدود الحالية

- بيانات مقدمي الخدمات والأعمال السابقة عينة أولية، وبعض السجلات تجريبية أو مستمدة من مصادر عامة لم تُتحقق منها بصورة مستقلة.
- قد تبقى الأسعار والتوفر ومدة التنفيذ والتغطية المكانية غير معلومة.
- أوزان الترتيب أولية، ودرجة المطابقة ليست احتمالًا للنجاح.
- نطاق النسخة الحالية ينتهي عند الترشيح؛ ولا يشمل الحجز أو الدفع أو التعاقد.
- يلزم استكمال المصادقة والتحكم بالوصول والتحقق من جاهزية النشر قبل الاستخدام الإنتاجي.

## فرص التطوير

- توسيع كتالوج الخدمات وتوثيق بيانات المزودين والأعمال السابقة عبر القطاعات الثقافية.
- معايرة معايير المطابقة بالتعاون مع مختصين في القطاع.
- تجربة ميدانية محدودة لقياس الملاءمة والتغطية وتجربة المستخدم.
- تطوير مؤشرات مجمعة عن الطلب على الخدمات وفجوات التغطية، دون اعتبارها وحدها دليلًا على نقص السوق.
- تحسين جاهزية النشر وأمن النظام واستكمال التحقق الهندسي.

## المساهمة

نرحب بالملاحظات والاقتراحات وتقارير الأخطاء عبر [Issues](../../issues).

## فريق العمل

طوّر المشروعَ فريقُ **نَسَق — Nasaq AI** ضمن هاكاثون AgentX 2026، في مسار الثقافة والتراث والذكاء الاصطناعي.

| الاسم | الدور |
|---|---|
| [الحسين علي أبو طالب](https://github.com/kahrhm2970-source) | منسق المشروع وإدارة المستودع |
| [يوسف العتيبي](https://github.com/YousefAl0taibi) | مهندس ذكاء اصطناعي |
| [لمى العنزي](https://github.com/lama-pulse) | عالمة بيانات |
| [هدى العمري](https://github.com/hudaalamr) | مطورة أنظمة خلفية |
| رنا البقمي | مطورة واجهات وتجربة المستخدم |

---

## English overview

Nasaq AI is an agentic AI prototype designed to support cultural project planning. It transforms natural-language project briefs into reviewable requirements, identifies relevant services, and recommends suitable providers using evidence from their capabilities and portfolios alongside available project constraints.

The architecture separates LLM-based understanding and orchestration from a structured matching engine. It supports both project-level and service-level matching, explains recommendations, and highlights missing information rather than assuming that every constraint has been satisfied.

The prototype is designed for expansion across cultural sectors. Current data coverage is limited, and the system is not yet production-ready. Further work includes data validation, matching calibration, field evaluation, and deployment security.

Setup and run instructions (in Arabic, with English commands): [docs/SETUP.md](docs/SETUP.md).
