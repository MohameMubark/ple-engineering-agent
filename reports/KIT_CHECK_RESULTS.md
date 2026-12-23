# KIT_CHECK_RESULTS.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 23 ديسمبر 2026  
**الغرض:** نتائج محاولات `kit check` — **تحذير: جميع النتائج أدناه بلومبينغ فقط (PLUMBING ONLY) وليست تقييماً رسمياً ولا درجة**

---

## 1. الحالة العامة

> **تنبيه مهم:** `kit` الرسمي مصمم لـ Linux. شُغّل هنا على Windows باستخدام نسخة معدّلة محلياً في `C:\Users\El_Bostan\work\ple` (تعديلات توافق Windows في `fcntl`/`posixpath`/`signal_stub`/`build.py`/`stack.py`/`artifacts.py`/`capture.py`) ومع **mock OpenAI-compatible proxy** محلي (منفذ 4000) وليس نموذجاً حقيقياً. لذلك النتائج تثبت سلامة السباكة (plumbing) فقط ولا تُعدّ تحققاً رسمياً ولا تُنتج درجة.

| العنصر | الحالة |
|-------|--------|
| Docker Desktop | ✅ 29.10.1 يعمل |
| `python:3.12-slim` | ✅ مسحوبة |
| builder image | ✅ `plebench-builder:5f1332de50594db5` |
| serve image | ✅ `plebench-serve:c71fb8c95c26c1ef` (من bundle 143 MiB) |
| نموذج حقيقي | ❌ mock proxy محلي (بلومبينغ فقط) |
| `HF_TOKEN` / مهام dev | ❌ غير متوفر (لذلك `artifacts` غير موجودة) |
| WSL2 Ubuntu / Linux رسمي | ❌ غير متاح حالياً |
| درجة رسمية | ❌ لم تُحصل |

---

## 2. سجل المحاولات

| المحاولة | النتيجة | التفاصيل |
|----------|---------|----------|
| 1 | ❌ build fail | فشل تنزيل `pydantic-core` (DNS مؤقت داخل builder) |
| 2 | ❌ build fail | فشل تنزيل `ifcopenshell` (52.4 MiB، DNS مؤقت)؛ بعده أُزيلت `ifcopenshell` الاختيارية من `requirements.txt` |
| 3 | ⚠️ build pass ثم `kit` fail | `bundle 144 MiB, built in 245 s; image plebench-serve:e53b543437e1080d`؛ ثم `OSError: [WinError 10038]` من `select.select` على pipe في `stack._wait_for_egress` (مشكلة Windows فقط)؛ أُصلح بقراءة pipe في خيط منفصل |
| 3-تشخيصي | ✅ serve stages pass | تشغيل `Checker._serve` مباشرة على الصورة المبنية: model/listen/smoke/mcp/cancel كلها PASS (mock proxy) |
| 4 | ❌ build fail (القرص ممتلئ) | `submission.yaml` PASS؛ `files` WARN (تقرير غير ملتزم)؛ build فشل exit 125 لأن C: وصل 0 بايت (`Read-only file system`) وDocker أعاد 502 |
| 5 | ❌ `kit` fail (Windows read-only) | بعد تفريغ مساحة وتعمير Docker: `submission.yaml` PASS؛ `kit` فشل بـ `PermissionError: [WinError 5]` على `.git/objects/pack/*.idx` عند إعادة تهيئة `source` (ملفات git للقراءة فقط على Windows)؛ أُصلح محلياً عبر `_rmtree_force` في `kit/build.py` |
| 6 | ⚠️ لم يكتمل | `submission.yaml` PASS و`files` PASS (49 files)؛ build اكتمل (`bundle 143 MiB, built in 10287 s`، صورة `plebench-serve:c71fb8c95c26c1ef`) لكن غلاف التشغيل أُلغي بإعادة تشغيل البيئة ولم تكتمل مراحل serve |
| 7 | ⚠️ كل مراحل serve PASS ثم `kit` fail | build أُعيد استخدامه؛ model/listen/smoke/mcp/cancel كلها PASS؛ ثم `artifacts` فشل بـ `AttributeError: module 'os' has no attribute 'O_NOFOLLOW'` (نقص خاص بـ Windows في kit نفسه)؛ أُصلح محلياً في `artifacts.py`/`capture.py` بـ `getattr(os, 'O_NOFOLLOW', 0)` |
| **8** | **✅ كل المراحل القابلة للتشغيل PASS + `artifacts` WARN** | **النتيجة النهائية أدناه؛ `ready=false` بسبب غياب `artifacts/` فقط** |

---

## 3. النتيجة النهائية (Run 8 — بلومبينغ فقط)

**الشجرة المفحوصة:** commit `8e2731a` على `main` (شجرة عمل نظيفة، 49 ملفاً staged)  
**المشغّل:** `E:\claim\test_harness\run_kit_check.py` (خارج المستودع) عبر `uv run python` في `C:\Users\El_Bostan\work\ple` مع `local.env` الذي يشير إلى mock proxy  
**السجل الكامل:** `E:\claim\test_harness\kitcheck_run8.out.log`  
**check.json:** `C:\Users\El_Bostan\.cache\plebench\ple-engineering-agent\check.json`

| المرحلة | الحالة | التفاصيل (من `check.json`) |
|---------|--------|-----------------------------|
| submission.yaml | **PASS** | `ple-engineering-agent: google-cloud/gemini-4-argon, egress none` |
| files | **PASS** | `49 files` |
| build | **PASS** | `bundle 143 MiB, reused: files, install and builder unchanged since the last build (--rebuild to build anyway); image plebench-serve:c71fb8c95c26c1ef` |
| model | **PASS** | `Gemini 4 Argon answered in 0.1 s through the egress proxy` |
| listen | **PASS** | `websocket accepted 14 s after start` |
| smoke | **PASS** | `hello.txt written, done in 19 s with 2 request(s), 1706 in / 61 out tokens; final message 'done\n\nOther files written:\n- /app/hello.txt (6 bytes)'` |
| mcp | **PASS** | `mcp.txt written, done in 14 s with 6 request(s), 2756 in / 102 out tokens; final message 'done\n\nOther files written:\n- /app/mcp.txt (12 bytes)'` |
| cancel | **PASS** | `done within 10 s of the cancel` |
| artifacts | **WARN** | `no artifacts/ yet: \`uv run python eval/run.py 'E:\claim\ple-engineering-agent'\` writes it` |

**حقول `check.json` النهائية:**

```json
{
  "requested": ["cancel"],
  "untested": [],
  "unready": "artifacts",
  "ready": false
}
```

**تفسير النتيجة:**

- جميع مراحل السباكة القابلة للتشغيل على هذا الجهاز **نجحت**: المخطط، الملفات، البناء، الاتصال بالنموذج عبر egress proxy، الاستماع على WebSocket، smoke، MCP discovery + tool call، والإلغاء خلال 10 ثوانٍ.
- المرحلة الوحيدة غير الناجحة هي `artifacts` وتحذيرها متوقع: ملفات `artifacts/` تُكتب فقط بتشغيل مجموعة dev عبر `eval/run.py`، وهذا يتطلب `HF_TOKEN` وبيانات نموذج حقيقية وشبكة الوصول إلى مجموعة PLE — وكلها غير متوفرة.
- لذلك `ready=false` و`unready="artifacts"`؛ **لا يجوز وصف هذه النتيجة بأنها اجتياز كامل لـ `kit check` ولا بأنها تحقق رسمي ولا درجة**.

---

## 4. تعديلات kit المحلية على Windows (خارج المستودع)

كل التعديلات في `C:\Users\El_Bostan\work\ple` فقط، ولا شيء منها داخل `E:\claim\ple-engineering-agent`:

| الملف | التعديل | السبب |
|-------|---------|-------|
| shims محلية | `fcntl` / `posixpath` / `signal_stub` | وحدات POSIX غير متاحة على Windows |
| `kit/build.py` | إصلاحات توافق + `_rmtree_force` | `shutil.rmtree` يفشل على ملفات `.git` ذات سمة Read-only على Windows |
| `kit/stack.py` | خيط قارئ لـ `_wait_for_egress` | `select.select` على Windows لا يقبل pipes (WinError 10038) |
| `kit/artifacts.py` / `kit/capture.py` | `getattr(os, "O_NOFOLLOW", 0)` و`getattr(os, "O_NONBLOCK", 0)` | الثوابت غير موجودة في `os` على Windows |

---

## 5. لماذا لا تُعد هذه نتيجة رسمية؟

1. `kit` المستخدم معدّل لتوافق Windows وليس نسخة Linux الرسمية النظيفة.
2. النموذج المستخدم هو mock proxy وليس `google-cloud/gemini-4-argon` الحقيقي؛ أرقام التوكنز والزمن لا تعكس نموذجاً فعلياً.
3. `artifacts` غير موجودة (`ready=false`) لأن مهام dev لم تُشغَّل (`HF_TOKEN` غير متوفر).
4. لا توجد درجة تقييم رسمية؛ التوزيع الرسمي للتقييم 12 checks + 14 rubric + 3 checks-judge = 29.
5. وفق التعليمات، لا يمكن الإعلان عن جاهزية المنافسة أو وجود درجة رسمية إلا بعد نجاح `kit check` الرسمي على Linux مع نموذج حقيقي.

---

## 6. الخطوات المطلوبة للتحقق الرسمي

1. توفير مساحة كافية على C: (~8.8 GB متاحة وقت الكتابة) وإعادة تثبيت WSL2 Ubuntu، أو استخدام خادم Linux.
2. استنساخ `google-research/ple` دون تعديلات على Linux.
3. إعداد `local.env` ببيانات نموذج حقيقية (خارج المستودع).
4. تشغيل `uv run python -m kit check ../ple-engineering-agent --env-file local.env --cancel-test`.
5. تشغيل `uv run python eval/run.py ../ple-engineering-agent --env-file local.env --tasks <task-id> --trials 1` لإنتاج `artifacts/` والحصول على أول درجة رسمية.
