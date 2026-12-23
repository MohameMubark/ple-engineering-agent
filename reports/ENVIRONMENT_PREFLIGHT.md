# ENVIRONMENT_PREFLIGHT.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 23 ديسمبر 2026 (تحديث بعد تثبيت WSL2 Ubuntu وإصلاح Docker ونجاح `kit check` الرسمي بلومبينغ)  
**الغرض:** فحص بيئة التشغيل الفعلية قبل محاولة Official Kit Check

---

## 1. معلومات النظام

| العنصر | القيمة |
|-------|--------|
| نظام التشغيل | Windows (Win32) + WSL2 `Ubuntu-24.04` (Ubuntu 24.04.5 LTS، kernel `6.18.58.1-microsoft-standard-WSL2`) |
| Python | Windows: 3.11.15 (venv الخاص بـ hermes) / Ubuntu: 3.12.3 |
| uv | Windows: 0.11.25 / Ubuntu: 0.14.0 (`/root/.local/bin/uv`) |
| Docker | Docker Desktop 29.10.1 (build c48360f) — يعمل في Windows ومتكامل مع Ubuntu عبر `/var/run/docker.sock` |
| بيانات Docker | `F:\DockerData\disk\docker_data.vhdx` (~4.2 GB) عبر Junction من `C:\Users\El_Bostan\AppData\Local\Docker\wsl\disk` |
| WSL | `docker-desktop` (افتراضية، Running، v2) + `Ubuntu-24.04` (Running، v2) على `F:\WSL\Ubuntu\ext4.vhdx` (~1.9 GB) |
| RAM مرئية | 15.88 GB |
| مساحة القرص | C: حرة 10.31 GB / E: حرة 2.42 GB / F: حرة ~9.3 GB (لقطة `E:\claim\test_harness\env_verification.log`) |
| موقع المشروع | `E:\claim\ple-engineering-agent` |
| نسخة kit الرسمية | `/root/ple` داخل Ubuntu عند commit `40357c9` (نظيفة دون تعديل) |
| نسخة kit تاريخية | `C:\Users\El_Bostan\work\ple` (مستنسخة ومعدّلة لتوافق Windows — Run 8 فقط) |

---

## 2. التبعيات المثبتة محلياً (بيئة الاختبار)

| الحزمة | الحالة | ملاحظات |
|-------|--------|---------|
| websockets 15.0.1 | ✅ مثبت | مطلوب لـ `taskbridge`/الاختبارات |
| openai 2.24.0 | ✅ مثبت | عميل `AsyncOpenAI` |
| openpyxl | ✅ مثبت | قراءة Excel |
| pdfplumber | ✅ مثبت | قراءة PDF |
| pint | ✅ مثبت | حسابات وحدات |
| python-docx | ✅ في `E:\claim\testdeps` | اختبارات محلية فقط |
| reportlab | ✅ في `E:\claim\testdeps` | يستخدمه اختبار e2e التخليقي |
| pydantic | ✅ مثبت | تبعية runtime |
| ifcopenshell | ⚠️ غير مثبت | اختياري؛ أُزيل من `requirements.txt` |
| huggingface-hub | ⚠️ غير مثبت | غير مطلوب لتشغيل الـ harness |
| بيئة kit على Ubuntu | ✅ `/root/ple/.venv` عبر `uv run` | أُنشئت تلقائياً باستخدام Python 3.12.3 |

---

## 3. صور Docker المحلية

| الصورة | الحالة |
|--------|--------|
| `python:3.12-slim` | ✅ `d348349087e7` (180 MB) |
| `plebench-builder:5f1332de50594db5` | ✅ `b5e4ee110a52` (1.13 GB، صورة builder للـ kit) |
| `plebench-serve:5d347bdb0d4b91fd` | ✅ `5a317fe9e705` (1.41 GB، مبنية على Linux من Run L1) |
| `plebench-serve:c71fb8c95c26c1ef` | ✅ `1f4dff2275a2` (1.41 GB، مبنية على Windows سابقاً — تاريخية) |

> أُعيد تهيئة Docker data disk ونقله إلى F: أثناء إصلاح المساحة؛ الصور الحالية تحقّق تشغيلها بـ `docker run --rm python:3.12-slim` في Windows وداخل Ubuntu (`E:\claim\test_harness\env_verification.log`).

---

## 4. بيانات الاعتماد والتكوين

| العنصر | الحالة | ملاحظات |
|-------|--------|---------|
| `E:\claim\local.env` | ✅ موجود (خارج المستودع، UTF-8 بدون BOM) | يحتوي قيماً مؤقتة فقط |
| `MODEL_API` | `google-cloud` | من `submission.yaml` |
| `MODEL_NAME` | `gemini-4-argon` | النموذج المعتمد |
| `MODEL_BASE_URL` | `https://your-model-endpoint/v1` | قيمة مؤقتة غير حقيقية |
| `MODEL_API_KEY` | `placeholder-not-used` | قيمة مؤقتة |
| `MODEL_PROXY_URL` | `http://localhost:4000` | يشير إلى mock proxy بلومبينغ (يعيد كتابته kit إلى `host.docker.internal:4000`) |
| `MODEL_PROXY_KEY` | `plumbing-only-mock-key` | مفتاح mock وهمي |
| `HF_TOKEN` | ❌ غير مضبوط | مطلوب لمجموعة PLE |
| `JUDGE_BASE_URL` / `JUDGE_API_KEY` | ❌ غير مضبوطة | مطلوبة لمهام Rubric/Checks-Judge |

**تحذير:** mock proxy ليس نموذجاً حقيقياً؛ أي نتائج kit باستخدامه هي **PLUMBING ONLY** ولا تمثل تقييماً هندسياً.

---

## 5. توفر أداة PLE Kit

| العنصر | الحالة | ملاحظات |
|-------|--------|---------|
| مستودع google-research/ple (رسمي نظيف) | ✅ داخل Ubuntu في `/root/ple` | commit `40357c9` (`Add Gemini Helium and point rules to Kaggle.`)؛ دون أي تعديل |
| مستودع google-research/ple (Windows تاريخي) | ✅ `C:\Users\El_Bostan\work\ple` | معدّل لتوافق Windows (`fcntl`/`posixpath`/`signal_stub` وإصلاحات `build.py`/`stack.py`/`artifacts.py`/`capture.py`) — Run 8 فقط |
| `kit check` الرسمي على Linux | ✅ Plumbing Only | Run L1 على `/root/entry-copy@efd9ff4`: 8 مراحل PASS + `artifacts` WARN، `KIT_EXIT=0`، `ready=false`؛ السجل `E:\claim\test_harness\kitcheck_linux_run1.out.log` و`kitcheck_linux_check.json` |
| `kit check` على Windows | ⚠️ تاريخي (بلومبينغ فقط) | Run 8 على commit `8e2731a`: 8 مراحل PASS + `artifacts` WARN (`ready=false`) |
| شبكة Ubuntu | ✅ تعمل | Ubuntu تصل إلى GitHub وتنزّل الحزم؛ الحاويات تصل إلى mock proxy على `host.docker.internal:4000`؛ WSL تصل إلى مضيف Windows `172.31.80.1:4000` |
| ملاحظة Git على Linux | ⚠️ | `git status` داخل Linux على `/mnt/e/...` يظهر `M AUDIT_REPORT.md` بسبب CRLF/LF؛ الحل المعتمد: استنساخ نسخة الاختبار داخل Ubuntu في `/root/entry-copy` |

---

## 6. المعوقات البيئية

| المعوق | الأولوية | التأثير | الحل المقترح |
|-------|---------|--------|--------------|
| اعتماد نموذج حقيقي غير متوفر | حرجة | لا يمكن تشغيل النموذج الفعلي أو إعادة `kit check` بنموذج حقيقي | توفير `MODEL_PROXY_URL`/`MODEL_PROXY_KEY` أو Vertex AI / `MODEL_BASE_URL` + `MODEL_API_KEY` بإذن صريح |
| `HF_TOKEN` غير مضبوط | عالية | لا يمكن تحميل مجموعة PLE أو إنتاج `artifacts/`؛ `ready=false` | طلب الوصول على Hugging Face |
| مساحة F: ~9.3 GB (أقل قليلاً من ~10 GB الموصى بها) | متوسطة | ضيقة لمجموعة dev كاملة؛ F: تستضيف WSL وبيانات Docker واللقطة | تشغيل مهام فردية، تحرير سجلات/مثبتات أو استخدام خادم أكبر |
| RAM مرئية 15.88 GB | متوسطة | أقل بقليل من 16.25 GB الموصى بها | تشغيل المهام فردياً أو خادم 32 GB |
| build الحاوية بطيء على Docker Desktop (454 ثانية، معظمها `chmod -R`) | منخفضة | يطيل `kit check` لكنه ينجح | استخدام cache البناء أو خادم Linux أصلي |
| `ifcopenshell` غير مثبت | منخفضة | لا قراءة IFC حتى يُثبَّت | تثبيت اختياري عند الحاجة |
| DNS متقطع داخل builder (تاريخي) | منخفضة | لم يتكرر في Run L1 | إعادة المحاولة عند الحاجة |

---

## 7. التوصية

1. ~~حفظ نتيجة `kit check` على Windows كدليل بلومبينغ فقط + تثبيت WSL2 Ubuntu + تشغيل kit الرسمي النظيف على Linux بلومبينغ.~~ ✅ تم (Run L1).
2. إعداد `E:\claim\local.env` ببيانات اعتماد نموذج حقيقية (خارج المستودع) بعد إذن صريح بالنداءات المدفوعة.
3. إعادة تشغيل `uv run python -m kit check /root/entry-copy --env-file /mnt/e/claim/local.env --cancel-test` داخل Ubuntu بنموذج حقيقي، وتوثيق النتيجة كـ Real Model Test.
4. ضبط `HF_TOKEN` وتشغيل أول مهمة dev عبر `eval/run.py` ثم إنتاج `artifacts/` والحصول على أول درجة رسمية.
