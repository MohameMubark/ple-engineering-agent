# ENVIRONMENT_PREFLIGHT.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 23 ديسمبر 2026  
**الغرض:** فحص بيئة التشغيل الفعلية قبل محاولة Official Kit Check

---

## 1. معلومات النظام

| العنصر | القيمة |
|-------|--------|
| نظام التشغيل | Windows (Win32) |
| Python | 3.11.15 (venv الخاص بـ hermes) |
| uv | 0.11.25 |
| Docker | Docker Desktop 29.10.1 (build c48360f) |
| WSL | توزيعة `docker-desktop` افتراضية فقط؛ Ubuntu غير متاح/تالف |
| RAM مرئية | 15.88 GB (الحرة ~1.16 GB وقت الفحص) |
| مساحة القرص | C: حرة ~8.8 GB (بعد تنظيف ذاكرة uv وإزالة صور Docker القديمة) / E: حرة ~9.06 GB |
| موقع المشروع | `E:\claim\ple-engineering-agent` |
| نسخة kit | `C:\Users\El_Bostan\work\ple` (مستنسخة ومعدّلة لتوافق Windows) |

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

---

## 3. صور Docker المحلية

| الصورة | الحالة |
|--------|--------|
| `python:3.12-slim` | ✅ مسحوبة (Digest sha256:d3483490...) |
| `plebench-builder:5f1332de50594db5` | ✅ موجودة (صورة builder للـ kit) |
| `ple-kit:latest`, `ple-kit-dind:latest` | موجودة من محاولات سابقة |

---

## 4. بيانات الاعتماد والتكوين

| العنصر | الحالة | ملاحظات |
|-------|--------|---------|
| `E:\claim\local.env` | ✅ موجود (خارج المستودع، UTF-8 بدون BOM) | يحتوي قيماً مؤقتة |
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
| مستودع google-research/ple | ✅ مستنسخ في `C:\Users\El_Bostan\work\ple` | نسخة معدّلة لتوافق Windows (`fcntl`/`posixpath`/`signal_stub` وإصلاحات `build.py`/`stack.py`/`artifacts.py`/`capture.py`) |
| وحدة `kit` | ✅ قابلة للاستيراد عبر `uv run` و`PYTHONPATH` | يحتاج `signal_stub.py` على Windows |
| `kit check` | ⚠️ يعمل على Windows (بلومبينغ فقط) | Run 8 على commit `8e2731a`: 8 مراحل PASS و`artifacts` WARN (`ready=false`)؛ التفاصيل في `KIT_CHECK_RESULTS.md` |
| `kit check` الرسمي على Linux | ❌ محجوب | يتطلب WSL2 Ubuntu أو خادم Linux |

---

## 6. المعوقات البيئية

| المعوق | الأولوية | التأثير | الحل المقترح |
|-------|---------|--------|--------------|
| WSL2 Ubuntu غير متاح | حرجة | لا يمكن تشغيل kit الرسمي دون تعديلات | إعادة تثبيت WSL2 Ubuntu (يتطلب مساحة على C:) أو خادم Linux |
| مساحة C: ~8.8 GB | متوسطة | كافية لـ `kit check` لكنها ضيقة لتثبيت WSL2 Ubuntu + مجموعة dev كاملة | متابعة التفريغ أو استخدام قرص/خادم آخر |
| اعتماد نموذج حقيقي غير متوفر | حرجة | لا يمكن تشغيل النموذج الفعلي | توفير بيانات model proxy/Vertex AI |
| `HF_TOKEN` غير مضبوط | عالية | لا يمكن تحميل مجموعة PLE | طلب الوصول على Hugging Face |
| RAM مرئية 15.88 GB | متوسطة | أقل بقليل من 16.25 GB الموصى بها | تشغيل المهام فردياً أو خادم 32 GB |
| DNS متقطع داخل builder | متوسطة | فشل تنزيل حزم في محاولات سابقة | تقليل التبعيات + إعادة المحاولة |

---

## 7. التوصية

1. حفظ نتيجة `kit check` على Windows كدليل بلومبينغ فقط.
2. توفير مساحة على C: ثم إعادة تثبيت WSL2 Ubuntu واستخدام Docker Desktop WSL integration (دون تشغيل `dockerd` داخل WSL).
3. إعداد `local.env` ببيانات اعتماد حقيقية (خارج المستودع).
4. تشغيل `kit check` الرسمي ثم أول مهمة dev عبر `eval/run.py`.
