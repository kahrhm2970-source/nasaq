# تشغيل خادم نسق محليًا

من جذر المستودع باستخدام Python 3.10 أو أحدث:

```bash
python3 -m pip install -r requirements.txt
python3 -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

افتح [توثيق API المحلي](http://127.0.0.1:8000/docs). ينشئ الخادم قاعدة العرض عند غيابها من بيانات الاختبار. لتغيير المسار أو أصول CORS، صدّر إعدادات `.env.example` في بيئة التشغيل. القاعدة المحلية تحتوي طلبات ونتائج العرض. أمر `python3 -m backend.app.db.database` يعيد بناء قاعدة العرض ويحذف نسختها القديمة.

| الطلب | الوظيفة |
| --- | --- |
| `GET /api/health` | فحص الخادم |
| `POST /api/projects/analyze` | تحليل الوصف وحفظ المتطلبات المقترحة |
| `PUT /api/projects/{id}/requirements` | اعتماد المستخدم للمتطلبات |
| `POST /api/projects/{id}/match` | تشغيل الوكيل والمطابقة بشكل متزامن |
| `GET /api/matching-runs/{run_id}` | قراءة حالة التشغيل والنتيجة والأحداث |

لتشغيل الاختبارات ثبّت `pytest` و`httpx` ثم شغّل `python3 -m pytest agent/tests matching/tests backend/tests -q`.

الفحوص الحالية تخص بيانات العرض والفحوص الدلالية المحلية. ربط الواجهة والتحقق بمخطط `shared/` الرسمي يتبعان توفر الحزمة. الخادم للاستخدام المحلي التجريبي ويحتاج تحكم وصول قبل استخدام بيانات مشاريع حقيقية.
