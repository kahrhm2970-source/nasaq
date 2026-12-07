# محرك المطابقة

الكود في `matching/`. محرك حتمي (استرجاع ← فحص قيود ← ترتيب ← بدائل) يقرأ SQLite للقراءة فقط عبر `matching/sqlite_tools.py`.

```sh
python -m matching.demo --project-id P-EDIT-001     # يطبع نتائج البحث والترتيب لمشروع من بيانات الاختبار
python -m pytest matching/tests -q
```

ملاحظة: `P-DOC-001` في بيانات الاختبار يستخدم كودًا قديمًا شاملًا (`production.film`). المحرك يقبله في العرض المباشر، لكن الخادم يرفض تشغيله (`409 legacy_service_code`).

سياسات الترتيب وتكافؤ الأنواع موثقة في [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).
