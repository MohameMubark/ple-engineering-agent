# PROTOCOL_TEST_RESULTS.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 23 ديسمبر 2026  
**الغرض:** نتائج اختبار بروتوكول WebSocket عبر فحص محلي (بلومبينغ فقط)

---

## 1. البروتوكول الرسمي المدعوم

يستخدم `serve.py` الملف الرسمي `taskbridge.py` (منسوخ من `sample_submissions/taskbridge.py`، Apache-2.0) عبر `taskbridge.run(handle_session)`.

### الرسائل الواردة (من المقيم إلى الوكيل)

| النوع | الحالة | الوصف |
|-------|--------|--------|
| `task` | ✅ | أول رسالة: `protocol`, `session`, `instruction`, `workdir`, `limits`, `mcp_servers` |
| `cancel` | ✅ | إلغاء المهمة وإرسال `done` خلال فترة السماح |
| `result` | ✅ | ردود المقيم على طلبات `exec`/`read_file`/`write_file`/`http` مربوطة بـ `id` |

### الرسائل الصادرة (من الوكيل إلى المقيم)

| النوع | الحالة | الوصف |
|-------|--------|--------|
| `exec` | ✅ | طلب تنفيذ أمر داخل Task Container |
| `read_file` | ✅ | قراءة ملف من Task Container |
| `write_file` | ✅ | كتابة ملف داخل Task Container (مع `append`/`content_b64`) |
| `http` | ✅ | طلب HTTP عبر Task Container (يستخدمه `MCPClient`) |
| `log` | ✅ | رسائل سجل أحادية الاتجاه |
| `usage` | ✅ | استهلاك الرموز |
| `done` | ✅ | إنهاء ناجح مع `final_message` |
| `error` | ✅ | إنهاء بخطأ مع `message` |

---

## 2. فحص البروتوكول المحلي بدون Docker (PLUMBING ONLY)

**الملف:** `E:\claim\test_harness\local_protocol_probe.py` (خارج المستودع)  
**التشغيل:** `python E:\claim\test_harness\local_protocol_probe.py`  
**النتيجة:** `PASS: local protocol plumbing probe (PLUMBING ONLY, not official)`

يشغّل الفحص `serve.py` الفعلي كعملية فرعية متصلة بـ mock OpenAI-compatible proxy محلي (منفذ 4000)، ويمثل مقيم PLE مصغراً يتحدث البروتوكول الرسمي، مع خادم MCP وهمي (streamable HTTP/SSE).

### 2.1 Smoke

| المقياس | النتيجة |
|---------|---------|
| الحالة | `completed` |
| `/app/hello.txt` | `'HELLO\n'` |
| أنواع الطلبات | `write_file: 1, read_file: 1` |
| `log` / `usage` | 3 / 2 |
| `final_message` | `done\n\nOther files written:\n- /app/hello.txt (6 bytes)` |
| الخطأ | `None` |

### 2.2 MCP Discovery + Tool Call

| المقياس | النتيجة |
|---------|---------|
| الحالة | `completed` |
| `mcp.txt` | `'MCP-DE06EE24'` (مطابق للكلمة المتوقعة) |
| أنواع الطلبات | `http: 4` (initialize / tools-list / tools-call ...)، `write_file: 1`, `read_file: 1` |
| الخطأ | `None` |

### 2.3 Cancel

| المقياس | النتيجة |
|---------|---------|
| الحالة | `completed` |
| `done_after_cancel` | `True` |
| أنواع الطلبات | `exec: 1` (كان قيد التنفيذ عند الإلغاء) |
| `final_message` | يبدأ بـ `Task stopped early: cancelled by the evaluator...` |
| الخطأ | `None` |

---

## 3. اختبارات تخليقية محلية إضافية

- `tests/test_agent_loop.py`: 4 turns، 4 tool calls، مخرجان (`section2_review.md` 297 بايت، `adjustments_summary.json` 338 بايت) عبر `LocalSession`.
- `tests/test_e2e_synthetic.py`: 6 tool calls، استخدام `pdf_reader`، DOCX صالح بحجم 36,919 بايت، والمخرجات الثلاثة موجودة.
- جميع هذه الاختبارات تستخدم بيانات تخليقية و`LocalSession` وليس نموذجاً حقيقياً ولا مقيم PLE رسمياً.

---

## 4. قيود الاختبار الحالي

1. الفحص المحلي لا يستخدم Docker ولا حاويات المهام الرسمية؛ هو يحاكي سلوك Task Container.
2. mock proxy ليس نموذجاً فعلياً؛ النتائج لا تمثل تقييماً هندسياً ولا درجات.
3. لم يُختبر الاتصال بنموذج حقيقي (`MODEL_BASE_URL`/`MODEL_API_KEY` حقيقيان غير متوفرين).
4. `kit check` على Windows (Run 8) هو فحص بلومبينغ فقط بسبب تعديلات توافق Windows على نسخة kit؛ `kit check` على Linux (Run S1 على خادم Ubuntu Server وRun L1 على WSL2) استخدم kit رسمياً نظيفاً لكن بـ mock proxy فقط؛ التحقق الرسمي يتطلب نموذجاً حقيقياً وبيانات اعتماد.
5. MCP اختُبر مع خادم وهمي يحاكي SSE/streamable HTTP؛ لم يُختبر مع خوادم MCP الخاصة بمهام PLE.

---

## 5. أوامر إعادة الاختبار

```powershell
# فحص البروتوكول المحلي (يتطلب mock proxy على المنفذ 4000)
python E:\claim\test_harness\local_protocol_probe.py

# اختبار حلقة الوكيل
$env:PYTHONPATH="E:\claim\ple-engineering-agent;E:\claim\testdeps"
python tests\test_agent_loop.py

# اختبار end-to-end التخليقي
python tests\test_e2e_synthetic.py

# اختبار التكاليف
$env:PYTHONPATH="."
python tests\test_cost_estimation.py
```
