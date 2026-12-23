# AUDIT_CORRECTIONS.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 23 ديسمبر 2026  
**الغرض:** تصحيح الاستنتاجات غير الدقيقة في `AUDIT_REPORT.md` وفقاً للتوثيق الرسمي لـ PLE والتنفيذ الحالي

---

## 1. ملخص التصحيحات

رُوجع `AUDIT_REPORT.md` وقُورن بالتوثيق الرسمي (`docs/protocol.md`، مخطط الإرسال، `sample_submissions/taskbridge.py`) وبالتنفيذ الحالي. التصحيحات التالية تعتمد على السلوك الفعلي للكود.

---

## 2. التصحيحات التفصيلية

### C2 — نقطة دخول السيرفر (`serve.py`)

**الاستنتاج الخاطئ:** "serve.py لا يحتوي على `app`؛ يجب إضافة FastAPI/WSGI."

**التصحيح:** البروتوكول الرسمي هو WebSocket server يبدأ بأمر شل في `serve`. لا حاجة إلى ASGI/WSGI. التنفيذ الحالي يستخدم `taskbridge.run(handle_session)` ويستمع على `0.0.0.0:$PORT`.

---

### H3 — قراءة `task.toml`

**الاستنتاج الخاطئ:** "يجب قراءة `task.toml` محلياً."

**التصحيح:** معلومات المهمة تأتي فقط من رسالة WebSocket الأولى `type: "task"` (`instruction`, `workdir`, `limits`, `mcp_servers`, `session`). لا يقرأ الوكيل `task.toml` أو `instruction.md` أو أي ملف تقييم محلياً.

---

### C7 — كتابة الملفات المسلَّمة

**الاستنتاج الخاطئ:** "استخدم `open()` داخل الحاوية لكتابة الملفات."

**التصحيح:** الـ harness يعمل في حاوية منفصلة عن Task Container. جميع عمليات القراءة/الكتابة على مسارات المهمة تتم عبر بروتوكول `session.exec`/`read_file`/`write_file`. لا يستخدم الوكيل `open()` على مسارات `/app`؛ القراءات تُنسخ إلى ذاكرة مؤقتة محلية ثم تُحلَّل، والكتابة تتم عبر `session.write_file` (بما فيها `produce_deliverable` و`word_generator`).

---

### M3 — معرف النموذج (`Model ID`)

**الاستنتاج الخاطئ:** "`gemini-4-argon` يحتاج التحقق من القائمة الرسمية."

**التصحيح:** الصيغة الصحيحة هي `google-cloud/gemini-4-argon` وقد اجتازت `kit check` لمرحلة `submission.yaml`: `[PASS] submission.yaml: ple-engineering-agent: google-cloud/gemini-4-argon, egress none`.

---

### C4, C5, C6 — أدوات Word / Email / IFC

**التصحيح:** بعض الحاويات توفر MCP servers، لذا يجب دعم اكتشاف الأدوات الديناميكي. التنفيذ الحالي:
- أدوات MCP تُكتشف عبر `taskbridge.MCPClient` من `task.mcp_servers` وتُسجَّل باسم `{server}__{tool}`.
- أدوات محلية بديلة: `word_reader`, `word_generator`, `email_reader`, `cad_reader` (مسح ملفات + قراءة IFC اختيارية عبر `ifcopenshell`)، `excel_reader`, `pdf_reader`.
- `ifcopenshell` غير مثبت في `requirements.txt` حالياً لتقليل مخاطر الشبكة؛ `cad_reader` يعيد خطأ واضحاً إن لم يكن متوفراً.

---

### البروتوكول (تصحيح إضافي)

- الرسالة الأولى هي `task` وليست `init`؛ لا يوجد `task_id` في المخطط الرسمي بل `session`.
- الرسائل الصادرة نوعان: طلبات (`exec`, `read_file`, `write_file`, `http`) مربوطة بـ `id`، ورسائل أحادية الاتجاه (`log`, `usage`, `done`, `error`).
- `ping`/`shutdown`/`task_result` ليست جزءاً من البروتوكول الرسمي؛ أُزيلت.
- `cancel` يُعالجه `taskbridge` ويرسل `done` خلال فترة السماح (`CANCEL_GRACE_SEC=10`).

---

### توزيع مهام التقييم (Grading Distribution)

| طريقة التقييم | العدد |
|-------------|-------|
| Checks | 12 |
| Rubric | 14 |
| Checks-Judge | 3 |
| **الإجمالي** | **29** |

---

## 3. الاستنتاجات الصحيحة التي احتُفظ بها

| المشكلة | ملاحظة |
|---------|--------|
| C1 — Import Paths | أُصلحت مسارات الاستيراد في `serve.py` و`ple_agent.py` والاختبارات |
| C3 — Circular Import | أُصلحت سابقاً عبر `core/types.py` |
| C4 — Word Support | أُضيفت `word_reader`/`word_generator` |
| C5 — Email Support | أُضيفت `email_reader` |
| C6 — IFC Support | `cad_reader` يدعم IFC اختيارياً عبر `ifcopenshell` |
| H1 — Time Budget | يُراقَب عبر `session.limits` و`AgentConfig` |
| H2 — Dynamic Tools | Tool Registry + MCP discovery |
| H5 — eval() | `calculator` لا يستخدم `eval()` غير مقيد |

---

## 4. الملفات الرئيسية المعنية

| الملف | الوصف |
|-------|-------|
| `submission.yaml` | المخطط الرسمي |
| `serve.py` | WebSocket server عبر `taskbridge` |
| `taskbridge.py` | helper البروتوكول الرسمي (Apache-2.0) |
| `ple_agent.py` | حلقة الوكيل والأدوات والتحقق |
| `requirements.txt` | تبعيات runtime فقط |
| `tests/` | اختبارات محلية و`LocalSession` |
| `reports/` | التقارير المحدثة |

---

## 5. الخطوة التالية

التحقق الرسمي على Linux عبر `kit check` ثم أول مهمة dev للحصول على درجة رسمية؛ لا يُبدأ في تطوير تخصصات إضافية قبل ذلك.
