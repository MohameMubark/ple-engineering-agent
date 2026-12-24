# IMPLEMENTATION_LOG.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 24 ديسمبر 2026  
**الغرض:** سجل تنفيذ المرحلة 2.1/2.2 — التوافق الرسمي والبروتوكول

> **تحديث لاحق (24 Dec 2026):** البيئة الرسمية الأساسية أصبحت **خادم Ubuntu Server مستقل** `mubark` (Ubuntu 26.04.1 LTS، Docker 29.1.3، `uv 0.14.0`، `/home/mubark/ple@40357c9` نظيف)، و`kit check` الرسمي غير المعدّل نجح بلومبينغ (Run S1: 8 مراحل PASS + `artifacts` WARN، `ready=false`، `KIT_EXIT=0`). بيئة WSL2 Ubuntu + Docker Desktop تبقى دليلاً سابقاً (Run L1). ما يلي سجل تاريخي للمرحلة 2.1/2.2؛ الحالة الحالية في `ENGINEERING_AGENT_DEVELOPMENT_STATUS.md` و`KIT_CHECK_RESULTS.md`.

---

## 1. ما تم تنفيذه

### 1.1 نموذج الإرسال (`submission.yaml`)
- المخطط الرسمي: `name`, `model_api`, `install`, `serve`, `env` (Mapping).
- `model_api: google-cloud/gemini-4-argon`.
- `install`: إنشاء venv عبر uv وتثبيت `requirements.txt`.
- `serve`: `/opt/harness/venv/bin/python {src}/serve.py`.
- `env`: `LOG_LEVEL: "info"` فقط (بيانات السرية خارج المستودع).

### 1.2 بروتوكول WebSocket الرسمي عبر `taskbridge`
- نُسخ `sample_submissions/taskbridge.py` (Apache-2.0) إلى جذر المستودع باسم `taskbridge.py`.
- `serve.py` يستدعي `taskbridge.run(handle_session)` ويستمع على `0.0.0.0:$PORT`.
- `PLEEngineeringAgent.run(session)` يعمل مع `taskbridge.Session` في الإنتاج ومع `tests/local_session.py:LocalSession` في الاختبارات المحلية.
- الرسائل الصادرة: طلبات `exec`/`read_file`/`write_file`/`http` مربوطة بـ `id`، ورسائل أحادية الاتجاه `log`/`usage`/`done`/`error`.
- الإلغاء (`cancel`): `taskbridge` يرسل `done` فوراً؛ الوكيل يعيد ملخصاً يوضح الإيقاف المبكر والعمل الجزئي المحفوظ.

### 1.3 الوكيل (`ple_agent.py`)
- حلقة model-driven عبر `AsyncOpenAI(base_url=MODEL_BASE_URL, api_key=MODEL_API_KEY, timeout=900, max_retries=0)` بمحاولتين لكل نداء.
- لا يوجد fallback heuristic بدون اعتماد؛ عند غياب الاعتماد يعيد الوكيل رسالة نهائية واضحة.
- الأدوات المدمجة (12): `exec`, `read_file`, `write_file`, `produce_deliverable`, `excel_reader`, `pdf_reader`, `word_reader`, `email_reader`, `cad_reader`, `word_generator`, `calculator`, `cost_estimation`.
- أدوات MCP: تُكتشف من `task.mcp_servers` عبر `taskbridge.MCPClient` وتُسجَّل باسم `{server}__{tool}` (مُنقّح إلى ≤64 حرفاً).
- القراءات: تُنسخ ملفات الحاويات إلى ذاكرة مؤقتة محلية عبر `session.exec("find ...")` + `session.read_result` ثم تُحلَّل محلياً.
- الكتابة: `produce_deliverable`/`write_file`/`word_generator` تستخدم `session.write_file` فقط؛ لا `open()` على مسارات المهمة.
- التحقق: إعادة قراءة الملفات عبر `session.read_file`، فحص الوجود وعدم الفراغ، والتحقق من `qty*rate==total` في مخرجات التكاليف.

### 1.4 تنظيف التبعيات
- `requirements.txt` يقتصر على تبعيات runtime: `openai`, `websockets`, `pydantic`, `pdfplumber`, `python-docx`, `openpyxl`, `pint`.
- أُزيلت `uv`, `pandas`, `huggingface-hub`, `python-dotenv` لتقليل مخاطر الشبكة أثناء build.
- أُزيل `ifcopenshell` (~52 MiB) لأنه اختياري في `cad_reader` وكان سبب فشل تنزيل متكرر؛ يمكن تثبيته لاحقاً عند الحاجة.

### 1.5 اختبارات وتحقق محلي
- `tests/test_agent_loop.py` — 4 turns، 4 tool calls، مخرجات ناجحة.
- `tests/test_e2e_synthetic.py` — 6 tool calls، PDF reader، DOCX صالح (36,919 بايت).
- `tests/test_cost_estimation.py` — 4 دوال عامة ناجحة.
- `E:\claim\test_harness\mock_model_proxy.py` — mock OpenAI-compatible proxy (بلومبينغ فقط) خارج المستودع.
- `E:\claim\test_harness\local_protocol_probe.py` — فحص بروتوكول محلي بدون Docker (Smoke + MCP + Cancel) ناجح.

### 1.6 محاولات `kit check` على Windows (بلومبينغ فقط)
- kit في `C:\Users\El_Bostan\work\ple` مع تعديلات توافق Windows.
- محاولة 1: فشل build عند تنزيل `pydantic-core` (DNS).
- محاولة 2: فشل build عند تنزيل `ifcopenshell` (DNS).
- بعد إزالة `ifcopenshell`: أُعيد تشغيل `kit check` مع `cancel_test=True` (النتيجة في `KIT_CHECK_RESULTS.md`).

### 1.7 تنظيف
- حُذف `task_protocol.py` القديم غير المستخدم (كان يتعارض مع البروتوكول الرسمي).
- أُعيدت كتابة جميع تقارير `reports/` لتطابق التنفيذ الحالي.

---

## 2. ما لم يتم تنفيذه بعد

| العنصر | السبب | الأولوية |
|-------|-------|---------|
| `kit check` رسمي على Linux دون تعديل | WSL2 Ubuntu غير متاح ومساحة C: غير كافية | حرجة |
| اعتماد نموذج حقيقي | لا تتوفر `MODEL_BASE_URL`/`MODEL_API_KEY` حقيقية | حرجة |
| `HF_TOKEN` ومهام dev الحقيقية | لا يوجد وصول لمجموعة PLE | عالية |
| أول درجة رسمية | يتطلب ما سبق | حرجة |
| تخصصات هندسية إضافية | متوقفة بقرار صريح حتى نجاح التوافق الرسمي | مؤجلة |
| `ifcopenshell` | أُزيل لتقليل مخاطر الشبكة | متوسطة |

---

## 3. القرارات المعمارية الرئيسية

1. **البروتوكول عبر `taskbridge` الرسمي:** لا نعيد اختراع wire format؛ نستخدم helper الرسمي كما هو.
2. **جلسة مجردة:** الوكيل يعتمد على واجهة `Session` (`exec`, `read_file`, `write_file`, `log`, `usage`, `request`) مما يسمح باختبارات محلية بدون Docker.
3. **لا `open()` على مسارات المهمة:** جميع عمليات القراءة/الكتابة تمر عبر البروتوكول.
4. **لا قراءة `task.toml`:** التعليمات من رسالة `task` فقط.
5. **لا بيانات مشروع ثابتة:** جميع الأدوات عامة وتقبل البيانات كمعاملات.
6. **mock proxy خارج المستودع:** يمنع تسرب أي شيء وهمي إلى الإرسال.

---

## 4. الملفات الرئيسية الحالية

- `submission.yaml` — المخطط الرسمي.
- `serve.py` — WebSocket server عبر `taskbridge`.
- `taskbridge.py` — helper البروتوكول الرسمي (Apache-2.0).
- `ple_agent.py` — حلقة الوكيل والأدوات والتحقق.
- `requirements.txt` — تبعيات runtime فقط.
- `tests/` — `local_session.py` واختبارات محلية.
- `reports/` — التقارير المحدثة.
- خارج المستودع: `E:\claim\local.env`, `E:\claim\test_harness\*`, `E:\claim\testdeps\*`.
