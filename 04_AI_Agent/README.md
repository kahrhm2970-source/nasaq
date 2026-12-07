# وكيل نسق

الكود في `agent/`: `service.py` (التحليل، واختيار الاستراتيجية، وحلقة الأدوات المحدودة)، و`model.py` (عميل OpenAI)، و`demo.py` (نموذج وهمي للاختبارات والعرض دون اتصال، ويُحقن صراحة فقط).

```sh
python -m agent.demo --offline --scope editing      # نموذج وهمي محقون صراحة + أدوات SQLite حقيقية
python -m agent.demo --scope editing                # حي: يتطلب OPENAI_API_KEY في بيئة الطرفية
```

لا يوجد مسار قواعد بديل. بدون مفتاح ودون `--offline` يتوقف الأمر برسالة واضحة. التفاصيل في [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).
