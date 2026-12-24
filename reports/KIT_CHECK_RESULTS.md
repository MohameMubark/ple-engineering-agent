# KIT_CHECK_RESULTS.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 24 ديسمبر 2026  
**الغرض:** نتائج محاولات `kit check` — **تحذير: جميع النتائج أدناه بلومبينغ فقط (PLUMBING ONLY) وليست تقييماً رسمياً ولا درجة**

---

## 1. الحالة العامة

> **تنبيه مهم:** آخر محاولة (Server Run S1) شُغّلت على **خادم Ubuntu Server مستقل** (`mubark`، HP Z230 SFF، Ubuntu 26.04.1 LTS، kernel `7.0.0-30-generic`، 4 أنوية، 9.0 GiB RAM) باستخدام **نسخة kit الرسمية النظيفة غير المعدّلة** `/home/mubark/ple@40357c9` وDocker `29.1.3` الأصلي من Ubuntu، لكن باستخدام **mock OpenAI-compatible proxy** خارج المستودع (منفذ 4000) وليس نموذجاً حقيقياً. المحاولة السابقة (Run L1) شُغّلت على WSL2 Ubuntu-24.04 بنفس نسخة kit الرسمية النظيفة وmock proxy؛ والمحاولات الأقدم (Run 1–8) على Windows باستخدام نسخة معدّلة محلياً في `C:\Users\El_Bostan\work\ple`. لذلك كل النتائج تثبت سلامة السباكة (plumbing) فقط ولا تُعدّ تحققاً رسمياً ولا تُنتج درجة.

| العنصر | الحالة |
|-------|--------|
| خادم Ubuntu Server المستقل (البيئة الأساسية) | ✅ `mubark` — Ubuntu 26.04.1 LTS، kernel `7.0.0-30-generic`، x86_64، i5-4590 (4 أنوية)، RAM 9.0 GiB + Swap 4.0 GiB، `/` 57G (43G حرة) |
| Docker على الخادم | ✅ Ubuntu `docker.io` 29.1.3 + `docker-buildx` 0.30.1 + `docker-compose-v2` 2.40.3 (بدون Docker Desktop) |
| WSL2 Ubuntu (بيئة Linux سابقة) | ✅ `Ubuntu-24.04` (24.04.5 LTS، kernel `6.18.58.1-microsoft-standard-WSL2`) على `F:\WSL\Ubuntu` (تاريخية) |
| نسخة kit الرسمية | ✅ `/home/mubark/ple` على الخادم عند commit `40357c9` (نظيفة دون تعديل) + `uv 0.14.0` |
| نسخة المستودع على الخادم | ✅ `/home/mubark/ple-engineering-agent` عند commit `84a809d` (50 ملفاً، شجرة نظيفة، GitHub Private) |
| بيانات Docker | ✅ على الخادم ضمن `/var/lib/docker` (النسخة السابقة على `F:\DockerData\disk\docker_data.vhdx` عبر Junction) |
| `python:3.12-slim` | ✅ `df5f432edede` |
| builder image | ✅ `plebench-builder:5f1332de50594db5` (1.13 GB) |
| serve image (الخادم) | ✅ `plebench-serve:34d78ea2e08d5389` (1.41 GB، من bundle 143 MiB) |
| serve image (WSL/Linux L1 تاريخي) | ✅ `plebench-serve:5d347bdb0d4b91fd` (`5a317fe9e705`، من bundle 143 MiB) |
| serve image (Windows تاريخي) | ✅ `plebench-serve:c71fb8c95c26c1ef` (`1f4dff2275a2`) |
| نموذج حقيقي | ❌ mock proxy خارج المستودع (بلومبينغ فقط) |
| `HF_TOKEN` / مهام dev | ❌ غير متوفر (لذلك `artifacts` غير موجودة) |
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
| 8 | ⚠️ Windows-hosted: كل المراحل القابلة للتشغيل PASS + `artifacts` WARN | تاريخي: kit معدّل محلياً على Windows، commit `8e2731a`؛ `ready=false` |
| L1 | ⚠️ WSL2 Linux رسمي نظيف: كل المراحل القابلة للتشغيل PASS + `artifacts` WARN | WSL2 Ubuntu-24.04.5 + Docker Desktop 29.10.1؛ kit غير معدّل `/root/ple@40357c9`، mock proxy، commit `efd9ff4`؛ `ready=false`؛ `KIT_EXIT=0` |
| **S1** | **✅ خادم Ubuntu Server مستقل رسمي نظيف: كل المراحل القابلة للتشغيل PASS + `artifacts` WARN** | **النتيجة الأساسية الحالية؛ خادم `mubark` Ubuntu 26.04.1 + Docker 29.1.3 + kit غير معدّل `/home/mubark/ple@40357c9` + mock proxy خارج المستودع، commit `84a809d`؛ `ready=false` بسبب غياب `artifacts/` فقط؛ `KIT_EXIT=0`** |

---

## 3. النتيجة الأساسية الحالية — Official Ubuntu Server Run S1 (بلومبينغ فقط)

**البيئة:** خادم Ubuntu Server مستقل — `mubark` (HP Z230 SFF Workstation)، Ubuntu 26.04.1 LTS، kernel `7.0.0-30-generic`، x86_64، Intel Core i5-4590 (4 أنوية)، 9.0 GiB RAM + 4.0 GiB Swap، `/` 57G (43G حرة)  
**Docker:** Ubuntu `docker.io` 29.1.3 + `docker-buildx` 0.30.1 + `docker-compose-v2` 2.40.3 (Docker Engine أصلي، بدون Docker Desktop)  
**نسخة kit:** `/home/mubark/ple` عند commit `40357c9` (`Add Gemini Helium and point rules to Kaggle.`) — **رسمية نظيفة دون أي تعديل**، `uv 0.14.0` في `/home/mubark/.local/bin/uv`  
**الشجرة المفحوصة:** `/home/mubark/ple-engineering-agent` عند commit `84a809d` (مستنسخة من GitHub Private، 50 ملفاً، شجرة نظيفة)  
**الأمر على الخادم:** `cd /home/mubark/ple && /home/mubark/.local/bin/uv run python -m kit check /home/mubark/ple-engineering-agent --env-file /home/mubark/local.env --cancel-test`  
**التوقيت:** `2026-12-24T14:09:04+00:00` → `2026-12-24T14:16:27+00:00` (~7 دقائق 23 ثانية)، `KIT_EXIT=0`  
**السجل الكامل:** `E:\claim\test_harness\kitcheck_server_run1.out.log` (من `/home/mubark/ple_test_harness/kitcheck_server_run1.log`)  
**check.json:** `E:\claim\test_harness\kitcheck_server_check.json` (من `/home/mubark/.cache/plebench/ple-engineering-agent/check.json`)  
**سجل الطلبات إلى mock proxy:** `E:\claim\test_harness\kitcheck_server_mock_requests.log` (10 طلبات)  
**النموذج:** mock proxy منفصل خارج المستودع في `/home/mubark/ple_test_harness/mock_model_proxy.py` ومفتاح/ملف بيئة `/home/mubark/local.env` (chmod 600، غير متتبع في Git) — **ليس نموذجاً حقيقياً**

| المرحلة | الحالة | التفاصيل (من `check.json`) |
|---------|--------|-----------------------------|
| submission.yaml | **PASS** | `ple-engineering-agent: google-cloud/gemini-4-argon, egress none` |
| files | **PASS** | `50 files` |
| build | **PASS** | `bundle 143 MiB, built in 93 s; image plebench-serve:34d78ea2e08d5389` |
| model | **PASS** | `Gemini 4 Argon answered in 0.0 s through the egress proxy` |
| listen | **PASS** | `websocket accepted 2 s after start` |
| smoke | **PASS** | `hello.txt written, done in 1 s with 2 request(s), 1706 in / 61 out tokens; final message 'done\n\nOther files written:\n- /app/hello.txt (6 bytes)'` |
| mcp | **PASS** | `mcp.txt written, done in 2 s with 6 request(s), 2756 in / 102 out tokens; final message 'done\n\nOther files written:\n- /app/mcp.txt (12 bytes)'` |
| cancel | **PASS** | `done within 10 s of the cancel` |
| artifacts | **WARN** | `no artifacts/ yet: uv run python eval/run.py /home/mubark/ple-engineering-agent writes it` |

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

- جميع مراحل السباكة القابلة للتشغيل على الخادم المستقل بنسخة kit الرسمية النظيفة **نجحت**: المخطط، الملفات، البناء (143 MiB / 93 ثانية)، الاتصال بالنموذج عبر egress proxy (mock)، الاستماع على WebSocket، smoke، MCP discovery + tool call، والإلغاء خلال 10 ثوانٍ.
- المرحلة الوحيدة غير الناجحة هي `artifacts` وتحذيرها متوقع: ملفات `artifacts/` تُكتب فقط بتشغيل مجموعة dev عبر `eval/run.py`، وهذا يتطلب `HF_TOKEN` وبيانات نموذج حقيقية — وكلها غير متوفرة.
- لذلك `ready=false` و`unready="artifacts"`؛ **لا يجوز وصف هذه النتيجة بأنها اجتياز كامل لـ `kit check` ولا بأنها تحقق رسمي ولا نتيجة نموذج حقيقي ولا درجة**.
- ملاحظة أداء: الخادم أسرع من Docker Desktop في البناء (93 ثانية مقابل 454 ثانية)؛ الذاكرة 9 GiB أقل من الموصى به (~16 GiB) لكنها كافية لـ `kit check` وتشغيل مهمة واحدة؛ المساحة `/` 43G حرة بعد سحب الصور وبناء الصور.

---

## 3.1 النتيجة السابقة — WSL2 Ubuntu Run L1 (بلومبينغ فقط)

**البيئة:** WSL2 `Ubuntu-24.04` (Ubuntu 24.04.5 LTS، kernel `6.18.58.1-microsoft-standard-WSL2`)  
**نسخة kit:** `/root/ple` عند commit `40357c9` (`Add Gemini Helium and point rules to Kaggle.`) — **رسمية نظيفة دون أي تعديل**  
**الشجرة المفحوصة:** `/root/entry-copy` عند commit `efd9ff4` (منسوخة داخل Ubuntu من `E:\claim\ple-engineering-agent`)  
**المشغّل:** `E:\claim\test_harness\ubuntu_kitcheck_linux.sh` عبر `wsl -d Ubuntu-24.04 -- bash /mnt/e/claim/test_harness/ubuntu_kitcheck_linux.sh`  
**الأمر داخل Ubuntu:** `uv run python -m kit check /root/entry-copy --env-file /mnt/e/claim/local.env --cancel-test`  
**التوقيت:** `2026-12-23T19:10:11+02:00` → `2026-12-23T19:21:13+02:00`، `KIT_EXIT=0`  
**السجل الكامل:** `E:\claim\test_harness\kitcheck_linux_run1.out.log` (سجل الأخطاء فارغ: `kitcheck_linux_run1.err.log`)  
**check.json:** `E:\claim\test_harness\kitcheck_linux_check.json` (نسخة من `/root/.cache/plebench/ple-engineering-agent/check.json`)  
**النموذج:** mock proxy محلي على المنفذ 4000 — **ليس نموذجاً حقيقياً**

| المرحلة | الحالة | التفاصيل (من `check.json`) |
|---------|--------|-----------------------------|
| submission.yaml | **PASS** | `ple-engineering-agent: google-cloud/gemini-4-argon, egress none` |
| files | **PASS** | `50 files` |
| build | **PASS** | `bundle 143 MiB, built in 454 s; image plebench-serve:5d347bdb0d4b91fd` |
| model | **PASS** | `Gemini 4 Argon answered in 0.2 s through the egress proxy` |
| listen | **PASS** | `websocket accepted 4 s after start` |
| smoke | **PASS** | `hello.txt written, done in 3 s with 2 request(s), 1706 in / 61 out tokens; final message 'done\n\nOther files written:\n- /app/hello.txt (6 bytes)'` |
| mcp | **PASS** | `mcp.txt written, done in 4 s with 6 request(s), 2756 in / 102 out tokens; final message 'done\n\nOther files written:\n- /app/mcp.txt (12 bytes)'` |
| cancel | **PASS** | `done within 10 s of the cancel` |
| artifacts | **WARN** | `no artifacts/ yet: uv run python eval/run.py /root/entry-copy writes it` |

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

- جميع مراحل السباكة القابلة للتشغيل على نسخة kit الرسمية النظيفة على Linux **نجحت**: المخطط، الملفات، البناء (143 MiB / 454 ثانية)، الاتصال بالنموذج عبر egress proxy (mock)، الاستماع على WebSocket، smoke، MCP discovery + tool call، والإلغاء خلال 10 ثوانٍ.
- المرحلة الوحيدة غير الناجحة هي `artifacts` وتحذيرها متوقع: ملفات `artifacts/` تُكتب فقط بتشغيل مجموعة dev عبر `eval/run.py`، وهذا يتطلب `HF_TOKEN` وبيانات نموذج حقيقية — وكلها غير متوفرة.
- لذلك `ready=false` و`unready="artifacts"`؛ **لا يجوز وصف هذه النتيجة بأنها اجتياز كامل لـ `kit check` ولا بأنها تحقق رسمي ولا نتيجة نموذج حقيقي ولا درجة**.

---

## 4. نتيجة Windows-hosted السابقة — Run 8 (تاريخية، بلومبينغ فقط)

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

**حقول `check.json` النهائية:** `requested: ["cancel"]`، `untested: []`، `unready: "artifacts"`، `ready: false`.

---

## 5. تعديلات kit المحلية على Windows (خارج المستودع، تاريخية)

كل التعديلات في `C:\Users\El_Bostan\work\ple` فقط، ولا شيء منها داخل `E:\claim\ple-engineering-agent` ولا في Run S1 على الخادم المستقل ولا في Run L1 على Linux:

| الملف | التعديل | السبب |
|-------|---------|-------|
| shims محلية | `fcntl` / `posixpath` / `signal_stub` | وحدات POSIX غير متاحة على Windows |
| `kit/build.py` | إصلاحات توافق + `_rmtree_force` | `shutil.rmtree` يفشل على ملفات `.git` ذات سمة Read-only على Windows |
| `kit/stack.py` | خيط قارئ لـ `_wait_for_egress` | `select.select` على Windows لا يقبل pipes (WinError 10038) |
| `kit/artifacts.py` / `kit/capture.py` | `getattr(os, "O_NOFOLLOW", 0)` و`getattr(os, "O_NONBLOCK", 0)` | الثوابت غير موجودة في `os` على Windows |

---

## 6. لماذا لا تُعد هذه النتيجة رسمية؟

1. النموذج المستخدم في Run S1 (وRun L1 وRun 8) هو mock proxy وليس `google-cloud/gemini-4-argon` الحقيقي؛ أرقام التوكنز والزمن لا تعكس نموذجاً فعلياً.
2. `artifacts` غير موجودة (`ready=false`) لأن مهام dev لم تُشغَّل (`HF_TOKEN` غير متوفر).
3. لا توجد درجة تقييم رسمية؛ التوزيع الرسمي للتقييم 12 checks + 14 rubric + 3 checks-judge = 29.
4. وفق التعليمات، لا يمكن الإعلان عن جاهزية المنافسة أو وجود درجة رسمية إلا بعد نجاح `kit check` الرسمي على Linux مع نموذج حقيقي وتشغيل `eval/run.py`.

---

**الخطوات المطلوبة للتحقق الرسمي (الخادم المستقل `mubark` هو البيئة الأساسية):**

1. ~~تجهيز بيئة Linux رسمية (WSL2 ثم خادم Ubuntu Server مستقل)، استنساخ `google-research/ple` دون تعديلات، وتشغيل `kit check` المرحلي بلومبينغ.~~ ✅ تم (Run L1 على WSL2 ثم Server Run S1 على الخادم — بلومبينغ عبر mock proxy فقط).
2. إعداد `/home/mubark/local.env` على الخادم ببيانات نموذج حقيقية (`MODEL_PROXY_URL`/`MODEL_PROXY_KEY` أو Google Cloud/Vertex AI) خارج المستودع وبإذن صريح للنداءات المدفوعة.
3. إعادة تشغيل `cd /home/mubark/ple && /home/mubark/.local/bin/uv run python -m kit check /home/mubark/ple-engineering-agent --env-file /home/mubark/local.env --cancel-test` على الخادم بنموذج حقيقي.
4. ضبط `HF_TOKEN` خارج المستودع وتشغيل `uv run python eval/run.py /home/mubark/ple-engineering-agent --env-file /home/mubark/local.env --tasks <task-id> --trials 1` لإنتاج `artifacts/` والحصول على أول درجة رسمية.
5. تدوير كلمة مرور الخادم الضعيفة وإعداد مصادقة مفتاح SSH قبل الاستخدام المكثف.
