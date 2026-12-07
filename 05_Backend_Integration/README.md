# الخادم

راجع [README.md](../README.md) لخطوات التشغيل، و[docs/DATA_CONTRACT.md](../docs/DATA_CONTRACT.md) لواجهة API ورموز الأخطاء.

```sh
python -m backend.app.db.seed --reset --dataset all
python -m uvicorn backend.app.main:app --port 8000
```

الخادم للاستخدام التجريبي المحلي، ولا يتضمن مصادقة.
