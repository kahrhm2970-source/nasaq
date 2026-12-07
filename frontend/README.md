# واجهة نَسَق

واجهة React عربية باتجاه RTL لكتابة وصف المشروع ومراجعة الاحتياجات وتنفيذ المطابقة وعرض أدلتها.

## التشغيل محليًا

من جذر المستودع، شغّل FastAPI في طرفية مستقلة.

```sh
python -m pip install -r requirements.txt
python -m backend.app.db.seed --reset --dataset all
python -m uvicorn backend.app.main:app --port 8000
```

ثم شغّل Vite من طرفية ثانية.

```sh
cd frontend
npm ci
npm run dev
```

افتح العنوان الذي يعرضه Vite. أثناء التطوير، يمرّر Vite طلبات `/api` إلى `http://127.0.0.1:8000`. يمكن تغيير هذا العنوان بوضع `NASAQ_DEV_API` في بيئة Vite. يُضبط `OPENAI_API_KEY` في بيئة FastAPI لتفعيل الوكيل الحي، وبدونه يعرض التحليل رسالة أن الوكيل غير مهيأ (لا يوجد بديل صامت). كتالوج الخدمات يُجلب من `GET /api/catalog`.

## البناء

```sh
cd frontend
npm ci
npm run build
```

المخرجات في `frontend/dist/`. عند الاستضافة على نطاق منفصل، عيّن `VITE_API_BASE_URL` إلى أصل FastAPI قبل البناء، واسمح بأصل الواجهة في `CORS_ORIGINS` في بيئة FastAPI. اترك `VITE_API_BASE_URL` فارغًا إذا كان خادم الاستضافة يمرّر `/api` إلى FastAPI على نفس النطاق.

تعرض شاشة «مشاريعي» آخر نتيجة لهذا المتصفح باستخدام معرّف التشغيل المحفوظ محليًا. يُعرض اختيار الجهة في جلسة المتصفح. إرسال طلبات التواصل يحتاج إلى مسار مستقل في الباك إند.

## تشغيل الواجهة وFastAPI من نفس الرابط

من جذر المستودع، ابنِ الواجهة ثم شغّل الخادم.

```sh
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

يقدّم FastAPI الواجهة على `/` والخدمات على `/api`. ينجز ملف `Dockerfile` نفس البناء للاستضافة، ويستمع الخادم على `PORT` إذا حدّدته المنصة.

لحفظ النتائج بين عمليات النشر، استخدم قرصًا دائمًا قابلًا للكتابة واضبط `CULTURAMATCH_DB` على ملف داخله. يتهيأ ملف العرض تلقائيًا عند أول تشغيل، لذلك يجب أن يتضمّن اسم الملف الجديد كلمة `demo`.
