# ENGINEERING_AGENT_DEVELOPMENT_STATUS.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**آخر تحديث:** 24 ديسمبر 2026  
**نوع التقرير:** تقرير تطوير مستقل — يفصل بين البنية التحتية، النموذج الحقيقي، المهام الهندسية، والنتيجة الرسمية.

> **قاعدة الحكم:** لا تُعتبر أي مرحلة ناجحة إلا **بدليل تشغيل فعلي** (أمر مُنفَّذ + سجل/مخرج + commit). كل نتيجة جزئية أو بلومبينغ تُوسم صراحةً بذلك، ولا تُرقّى إلى «اختبار نموذج حقيقي» أو «تقييم هندسي» أو «نتيجة رسمية».

---

## 0. لوحة الحالة العامة

| المجال | الحالة | الدليل | هل هي نتيجة رسمية؟ |
|--------|--------|--------|---------------------|
| **Infrastructure Tests** | ✅ ناجحة (Plumbing Only) | اختبارات محلية تخليقية + فحص بروتوكول محلي + `kit check` الرسمي **غير المعدّل** على **خادم Ubuntu Server مستقل** (Run S1، mock) وعلى WSL2 Ubuntu (Run L1، mock) + Windows-hosted Run 8 (تاريخي) | ❌ لا |
| **Real Model Tests** | ⛔ لم تبدأ (محجوبة ببيانات الاعتماد) | لا يوجد أي اتصال حقيقي بـ `gemini-4-argon` | ❌ لا |
| **Engineering Task Tests** | ⛔ لم تبدأ | لا يوجد `HF_TOKEN`؛ لم تُشغَّل أي مهمة dev؛ `artifacts/` غير موجودة | ❌ لا |
| **Official Grading Results** | ❌ لا توجد | لم يُشغَّل المقيّم الرسمي | — |
| **أول درجة رسمية** | ❌ لم تُحصل | الخادم المستقل جاهز؛ يتبقى اعتماد نموذج حقيقي + `HF_TOKEN` | — |

**الخلاصة:** النظام الحالي **Plumbing Prototype مُتحقَّق منه تشغيلياً**، بما في ذلك على **نسخة kit الرسمية النظيفة غير المعدّلة على خادم Ubuntu Server المستقل** (`mubark`، Ubuntu 26.04.1 LTS، Docker 29.1.3، `/home/mubark/ple@40357c9`، Run S1، mock proxy فقط). لا توجد بعد أي نتيجة نموذج حقيقي ولا أي نتيجة تقييم هندسي ولا أي درجة رسمية حتى تاريخ هذا التقرير.

---

## 1. Infrastructure Tests

### 1.1 ملخص الاختبارات المنفذة

| الاختبار | البيئة | الحالة | الدليل |
|----------|--------|--------|--------|
| `tests/test_cost_estimation.py` | Windows، Python 3.11.15، بيانات تخليقية | ✅ PASS | 4 دوال عامة؛ اكتشاف 3 بنود مفقودة من 5 (`30 inch RCP`, `Aggregate Base 6 inch`, `Access Road`) |
| `tests/test_agent_loop.py` | `LocalSession`، استجابات نموذج مُبرمجة مسبقاً | ✅ PASS | 4 turns، 4 tool calls، مخرجان (`section2_review.md` 297B، `adjustments_summary.json` 338B) |
| `tests/test_e2e_synthetic.py` | `LocalSession`، بيانات تخليقية | ✅ PASS | 6 tool calls، استخدام `pdf_reader`، DOCX صالح 36,919B، 3 مخرجات |
| `local_protocol_probe.py` (خارج المستودع) | `serve.py` حقيقي + mock proxy | ✅ PASS (Plumbing Only) | SMOKE: `hello.txt='HELLO\n'`؛ MCP: `mcp.txt='MCP-DE06EE24'` مع `http:4`؛ CANCEL: `done_after_cancel=True` |
| **Official Ubuntu Server `kit check` — Run S1** | **خادم Ubuntu Server مستقل `mubark` (Ubuntu 26.04.1 LTS، kernel `7.0.0-30-generic`، 4 أنوية، 9.0 GiB RAM) + Docker 29.1.3 + kit رسمي نظيف `/home/mubark/ple@40357c9` + mock proxy خارج المستودع** | **⚠️ Plumbing Only: 8 مراحل PASS + `artifacts` WARN (`KIT_EXIT=0`)** | `reports/KIT_CHECK_RESULTS.md`، `E:\claim\test_harness\kitcheck_server_run1.out.log`، `E:\claim\test_harness\kitcheck_server_check.json`، `E:\claim\test_harness\kitcheck_server_mock_requests.log`، commit المفحوص `84a809d` |
| Linux official `kit check` — Run L1 (WSL2، سابق) | WSL2 Ubuntu 24.04.5 + Docker Desktop 29.10.1 + kit رسمي نظيف `/root/ple@40357c9` + mock proxy | ⚠️ Plumbing Only: 8 مراحل PASS + `artifacts` WARN (`KIT_EXIT=0`) | `reports/KIT_CHECK_RESULTS.md`، `E:\claim\test_harness\kitcheck_linux_run1.out.log`، `E:\claim\test_harness\kitcheck_linux_check.json`، commit المفحوص `efd9ff4` |
| Windows-hosted `kit check` — Run 8 (تاريخي) | Docker Desktop 29.10.1 + kit معدّل محلياً + mock proxy | ⚠️ Plumbing Only: 8 مراحل PASS + `artifacts` WARN | `reports/KIT_CHECK_RESULTS.md`، `E:\claim\test_harness\kitcheck_run8.out.log`، `C:\Users\El_Bostan\.cache\plebench\ple-engineering-agent\check.json` |

**ملاحظة:** اختبارات `LocalSession` تستخدم استجابات نموذج مُبرمجة (وليس نموذجاً حقيقياً) وتُثبت سلامة الحلقة والأدوات والتحقق من المخرجات فقط.

### 1.2 Official Ubuntu Server `kit check` — Run S1 (الدليل الأساسي الحالي، Plumbing Only)

- **البيئة:** خادم Ubuntu Server مستقل `mubark` (HP Z230 SFF Workstation)، Ubuntu 26.04.1 LTS، kernel `7.0.0-30-generic`، x86_64، Intel Core i5-4590 (4 أنوية)، 9.0 GiB RAM + 4.0 GiB Swap، `/` 57G (43G حرة بعد البناء).
- **Docker:** Ubuntu `docker.io` 29.1.3 + `docker-buildx` 0.30.1 + `docker-compose-v2` 2.40.3 (Docker Engine أصلي، بدون Docker Desktop).
- **نسخة kit:** استنساخ رسمي نظيف **دون أي تعديل** في `/home/mubark/ple` عند commit `40357c9` (`Add Gemini Helium and point rules to Kaggle.`) عبر `uv 0.14.0` في `/home/mubark/.local/bin/uv`.
- **الشجرة المفحوصة:** `/home/mubark/ple-engineering-agent` عند commit `84a809d` (مستنسخة من GitHub Private `MohameMubark/ple-engineering-agent`، 50 ملفاً، شجرة نظيفة، 6 commits).
- **الأمر على الخادم:** `cd /home/mubark/ple && /home/mubark/.local/bin/uv run python -m kit check /home/mubark/ple-engineering-agent --env-file /home/mubark/local.env --cancel-test`.
- **التوقيت:** بدأ `2026-12-24T14:09:04+00:00`، انتهى `2026-12-24T14:16:27+00:00` (~7 دقائق 23 ثانية)، `KIT_EXIT=0`.
- **طبيعة النموذج:** mock OpenAI-compatible proxy منفصل خارج المستودع في `/home/mubark/ple_test_harness/mock_model_proxy.py` مع `/home/mubark/local.env` (chmod 600، غير متتبع) — **ليس نموذجاً حقيقياً**.
- **الأدلة:** `E:\claim\test_harness\kitcheck_server_run1.out.log`، `E:\claim\test_harness\kitcheck_server_check.json`، `E:\claim\test_harness\kitcheck_server_mock_requests.log` (10 طلبات).

| المرحلة | الحالة | التفاصيل (من `check.json`) |
|---------|--------|-----------------------------|
| `submission.yaml` | PASS | `ple-engineering-agent: google-cloud/gemini-4-argon, egress none` |
| `files` | PASS | `50 files` |
| `build` | PASS | `bundle 143 MiB, built in 93 s; image plebench-serve:34d78ea2e08d5389` |
| `model` | PASS* | `Gemini 4 Argon answered in 0.0 s through the egress proxy` (*عبر mock proxy) |
| `listen` | PASS | `websocket accepted 2 s after start` |
| `smoke` | PASS | `hello.txt written, done in 1 s with 2 request(s), 1706 in / 61 out tokens; final message 'done\n\nOther files written:\n- /app/hello.txt (6 bytes)'` |
| `mcp` | PASS | `mcp.txt written, done in 2 s with 6 request(s), 2756 in / 102 out tokens; final message 'done\n\nOther files written:\n- /app/mcp.txt (12 bytes)'` |
| `cancel` | PASS | `done within 10 s of the cancel` |
| `artifacts` | WARN | `no artifacts/ yet: uv run python eval/run.py /home/mubark/ple-engineering-agent writes it` |

**حقول `check.json`:** `requested: ["cancel"]`، `untested: []`، `unready: "artifacts"`، `ready: false`.

**لماذا `ready=false`؟** فقط لأن `artifacts/` غير موجودة؛ إنتاجها يتطلب تشغيل مجموعة dev عبر `eval/run.py` وهو محجوب بـ `HF_TOKEN` والنموذج الحقيقي. لذلك لا يمكن وصف النتيجة بـ «اجتياز كامل» ولا «تحقق رسمي» ولا «نتيجة نموذج حقيقي».

**ملاحظة أداء:** build الحاوية استغرق 93 ثانية على الخادم مقابل 454 ثانية على Docker Desktop. الذاكرة 9 GiB أقل من الموصى بها (~16 GiB) لكنها كافية لـ `kit check` ولمهمة dev فردية.

### 1.3 Official Linux `kit check` — Run L1 (WSL2، دليل سابق، Plumbing Only)

- **البيئة:** WSL2 `Ubuntu-24.04` (Ubuntu 24.04.5 LTS، kernel `6.18.58.1-microsoft-standard-WSL2`) مثبتة على `F:\WSL\Ubuntu`، مع Docker Desktop 29.10.1 وتكامل WSL مفعّل (`IntegratedWslDistros: ["Ubuntu-24.04"]`) وبيانات Docker على `F:\DockerData\disk` عبر Junction.
- **نسخة kit:** استنساخ رسمي نظيف **دون أي تعديل** في `/root/ple` عند commit `40357c9` (`Add Gemini Helium and point rules to Kaggle.`)، مع `uv 0.14.0`.
- **الشجرة المفحوصة:** نسخة Linux نظيفة `/root/entry-copy` عند commit `efd9ff4` (منسوخة داخل Ubuntu لتجنب فرق CRLF/LF في `AUDIT_REPORT.md`).
- **الأمر (داخل Ubuntu):** `uv run python -m kit check /root/entry-copy --env-file /mnt/e/claim/local.env --cancel-test` عبر `E:\claim\test_harness\ubuntu_kitcheck_linux.sh`.
- **التوقيت:** بدأ `2026-12-23T19:10:11+02:00`، انتهى `2026-12-23T19:21:13+02:00`، `KIT_EXIT=0`.
- **طبيعة النموذج:** mock OpenAI-compatible proxy محلي على المنفذ 4000 (`E:\claim\test_harness\mock_model_proxy.py`) — **ليس نموذجاً حقيقياً**.

| المرحلة | الحالة | التفاصيل (من `check.json`) |
|---------|--------|-----------------------------|
| `submission.yaml` | PASS | `ple-engineering-agent: google-cloud/gemini-4-argon, egress none` |
| `files` | PASS | `50 files` |
| `build` | PASS | `bundle 143 MiB, built in 454 s; image plebench-serve:5d347bdb0d4b91fd` |
| `model` | PASS* | `Gemini 4 Argon answered in 0.2 s through the egress proxy` (*عبر mock proxy) |
| `listen` | PASS | `websocket accepted 4 s after start` |
| `smoke` | PASS | `hello.txt written, done in 3 s with 2 request(s), 1706 in / 61 out tokens; final message 'done\n\nOther files written:\n- /app/hello.txt (6 bytes)'` |
| `mcp` | PASS | `mcp.txt written, done in 4 s with 6 request(s), 2756 in / 102 out tokens; final message 'done\n\nOther files written:\n- /app/mcp.txt (12 bytes)'` |
| `cancel` | PASS | `done within 10 s of the cancel` |
| `artifacts` | WARN | `no artifacts/ yet: uv run python eval/run.py /root/entry-copy writes it` |

**حقول `check.json`:** `requested: ["cancel"]`، `untested: []`، `unready: "artifacts"`، `ready: false`.

**لماذا `ready=false`؟** فقط لأن `artifacts/` غير موجودة؛ إنتاجها يتطلب تشغيل مجموعة dev عبر `eval/run.py` وهو محجوب بـ `HF_TOKEN` والنموذج الحقيقي. لذلك لا يمكن وصف النتيجة بـ «اجتياز كامل» ولا «تحقق رسمي» ولا «نتيجة نموذج حقيقي».

**ملاحظة أداء:** استغرق build الحاوية 454 ثانية معظمها في `chmod -R u-s,g-s,a+rX /opt/harness` على Docker Desktop (بطيء لكنه ناجح).

### 1.4 Windows-hosted `kit check` — Run 8 (تاريخي، Plumbing Only)

- **الشجرة المفحوصة:** commit `8e2731a` على `main` (شجرة نظيفة، 49 ملفاً staged).
- **طبيعة الفحص:** نسخة kit معدّلة لتوافق Windows في `C:\Users\El_Bostan\work\ple` + mock proxy — **تاريخية وليست رسمية** (استُبدلت بـ Run L1 على Linux النظيف).

| المرحلة | الحالة | التفاصيل |
|---------|--------|----------|
| `submission.yaml` | PASS | `ple-engineering-agent: google-cloud/gemini-4-argon, egress none` |
| `files` | PASS | `49 files` |
| `build` | PASS | `bundle 143 MiB, reused ...; image plebench-serve:c71fb8c95c26c1ef` |
| `model` | PASS* | `Gemini 4 Argon answered in 0.1 s through the egress proxy` (*عبر mock proxy) |
| `listen` | PASS | `websocket accepted 14 s after start` |
| `smoke` | PASS | `hello.txt written, done in 19 s with 2 request(s), 1706 in / 61 out tokens` |
| `mcp` | PASS | `mcp.txt written, done in 14 s with 6 request(s), 2756 in / 102 out tokens` |
| `cancel` | PASS | `done within 10 s of the cancel` |
| `artifacts` | WARN | `no artifacts/ yet: uv run python eval/run.py ... writes it` |

**حقول `check.json`:** `requested: ["cancel"]`، `untested: []`، `unready: "artifacts"`، `ready: false`.

### 1.5 تعديلات Windows المحلية (خارج المستودع، تاريخية)

كلها في `C:\Users\El_Bostan\work\ple` فقط ولا يوجد منها شيء في `E:\claim\ple-engineering-agent`، ولا تُستخدم في Run L1 على Linux:

| الملف/المكوّن | التعديل | السبب |
|---------------|---------|-------|
| shims محلية | `fcntl` / `posixpath` / `signal_stub` | وحدات POSIX غير متاحة على Windows |
| `kit/build.py` | إصلاحات توافق + `_rmtree_force` | `shutil.rmtree` يفشل على ملفات `.git` ذات سمة Read-only |
| `kit/stack.py` | خيط قارئ لـ `_wait_for_egress` | `select.select` على Windows لا يقبل pipes |
| `kit/artifacts.py` / `kit/capture.py` | `getattr(os, "O_NOFOLLOW"/"O_NONBLOCK", 0)` | الثوابت غير موجودة في `os` على Windows |

### 1.6 ما لا تُثبته اختبارات البنية التحتية

1. لا تُثبت الاتصال الحقيقي بـ `google-cloud/gemini-4-argon` (استُخدم mock proxy في Run 8 وRun L1 وRun S1).
2. لا تُثبت جودة التخطيط أو الحسابات أو فهم المستندات الهندسية.
3. لا تُثبت MCP حقيقياً ولا ملفات PLE حقيقية (استُخدمت مهام kit التخليقية: `hello.txt` و`mcp.txt`).
4. لا تنتج `artifacts/` ولا درجة تقييم.

---

## 2. Real Model Tests

**الحالة:** ⛔ لم تبدأ — محجوبة بغياب بيانات الاعتماد الحقيقية (البيئة أصبحت جاهزة).

| المتطلب | الحالة | ملاحظات |
|---------|--------|---------|
| خادم Ubuntu Server مستقل جاهز لاختبار النموذج | ✅ جاهز | `mubark` (Ubuntu 26.04.1 LTS، Docker 29.1.3، `/home/mubark/ple@40357c9` نظيف) — أُثبت تشغيلياً في Run S1 (بلومبينغ فقط) |
| WSL2 Ubuntu (بيئة Linux سابقة) | ✅ جاهز | Ubuntu-24.04 + Docker Desktop 29.10.1 + `/root/ple@40357c9` (Run L1 plumbing) |
| `MODEL_PROXY_URL` / `MODEL_PROXY_KEY` حقيقيان (أو `MODEL_BASE_URL` + `MODEL_API_KEY` / Vertex AI) | ❌ غير متوفر | `/home/mubark/local.env` على الخادم (و`E:\claim\local.env` سابقاً) يحتوي قيماً مؤقتة تشير إلى mock proxy |
| Google Cloud Authentication | ❌ غير مهيأة | لم يُنفَّذ أي إعداد |
| اختبار اتصال حقيقي بـ `gemini-4-argon` عبر egress proxy الرسمي | ❌ لم يُنفَّذ | الدليل الوحيد المتوفر هو استجابة mock proxy |
| إعادة `kit check` على الخادم بنموذج حقيقي | ❌ لم يُنفَّذ | يتطلب اعتماداً حقيقياً في `/home/mubark/local.env` |

**الدليل المطلوب لاعتبار هذه المرحلة ناجحة:** سجل طلبات/استجابات فعلي إلى النموذج الحقيقي (بدون mock)، ونتيجة `kit check` على Linux غير معدّل مع `model`/`smoke`/`mcp`/`cancel` ناجحة بنموذج حقيقي، مع إخفاء المفاتيح.

**قيود:** لا تُجرى أي نداءات مدفوعة للنموذج بدون إذن صريح من المستخدم.

---

## 3. Engineering Task Tests

**الحالة:** ⛔ لم تبدأ — لم تُشغَّل أي مهمة هندسية حقيقية.

| المتطلب | الحالة |
|---------|--------|
| `HF_TOKEN` للوصول إلى مجموعة PLE | ❌ غير مضبوط |
| تحميل مهام dev الرسمية | ❌ لم يحدث |
| تشغيل أي مهمة عبر `eval/run.py` | ❌ لم يحدث |
| وجود `artifacts/` | ❌ غير موجودة (وهذا سبب `artifacts` WARN في `kit check`) |
| بيئة الخادم + kit رسمي جاهزان | ✅ جاهزان (Run S1 plumbing) |

### 3.1 المهام المخطط تشغيلها (وفق التوزيع الرسمي)

| التخصص | عدد المهام | الحالة |
|---------|------------|--------|
| Civil Engineering | 9 | ⛔ لم تُشغَّل |
| Electrical Engineering | 9 | ⛔ لم تُشغَّل |
| Mechanical Engineering | 7 | ⛔ لم تُشغَّل |
| Structural Engineering | 4 | ⛔ لم تُشغَّل |
| **الإجمالي** | **29** | **⛔ لم تُشغَّل** |

**الدليل المطلوب لاعتبار المرحلة ناجحة:** تشغيل فعلي لمهام dev عبر `eval/run.py` على Linux رسمي مع نموذج حقيقي، وإنتاج المخرجات المطلوبة لكل مهمة، وتسجيل النتائج الفعلية دون أي تعديل يدوي أو توجيه خاص بمعرّف المهمة.

---

## 4. Official Grading Results

**الحالة:** ❌ لا توجد نتائج رسمية.

| البند | القيمة |
|-------|--------|
| تشغيل المقيّم الرسمي | ❌ لم يحدث |
| نتائج Checks | — |
| نتائج Rubric | — |
| نتائج Checks-Judge | — |
| أول درجة رسمية | ❌ لم تُحصل |

**توزيع طرق التقييم الرسمي (للسياق فقط، وليس نتائج):** 12 Checks + 14 Rubric + 3 Checks-Judge = 29 مهمة/تقييم.

**لا تُدرج أي أرقام أو درجات هنا إلا بعد تشغيل رسمي فعلي مع مسار ملف النتائج.**

---

## 5. خطة المراحل القادمة ومعايير القبول

| المرحلة | الهدف | الحالة الحالية | الدليل المطلوب للاعتماد |
|---------|-------|----------------|--------------------------|
| **Phase 1 — Linux Environment** | خادم Ubuntu Server مستقل مع `google-research/ple` نظيف بدون تعديلات Windows | ✅ **مكتملة (24 Dec 2026)** — خادم `mubark` (Ubuntu 26.04.1 LTS، 4 أنوية، 9 GiB RAM، Docker 29.1.3، `uv 0.14.0`، `/home/mubark/ple@40357c9` نظيف، `/home/mubark/ple-engineering-agent@84a809d`)، نجاح `kit check` الرسمي Run S1 (plumbing only)؛ WSL2 Ubuntu-24.04 Run L1 سابق | ✅ `kitcheck_server_run1.out.log`؛ `kitcheck_server_check.json`؛ `kitcheck_server_mock_requests.log`؛ `kitcheck_linux_run1.out.log`؛ `env_verification.log`؛ commits `efd9ff4` و`84a809d` |
| **Phase 2 — Real Model Connection** | Google Cloud Auth + `MODEL_PROXY_URL` / `MODEL_PROXY_KEY` + اختبار `gemini-4-argon` حقيقي | ⛔ محجوبة ببيانات الاعتماد (البيئة جاهزة) | سجلات طلبات حقيقية عبر egress proxy ونتيجة `kit check` مراحل model/smoke/mcp/cancel بنموذج حقيقي |
| **Phase 3 — Run 29 Dev Tasks** | تشغيل 9 Civil + 9 Electrical + 7 Mechanical + 4 Structural | ⛔ محجوبة بـ `HF_TOKEN` + Phase 2 | `artifacts/` ناتجة عن `eval/run.py` ونتائج/درجات محفوظة لكل مهمة |
| **Phase 4 — Improve Agent** | تحسين Planning، Tool Selection، Engineering Calculations، Document Understanding، Independent Verification، Deliverable Generation بناءً على الأخطاء الفعلية | ⛔ لم تبدأ | مقارنة نتائج قبل/بعد بأدلة تشغيل، دون أي بيانات مشروع ثابتة أو توجيه بمعرّف مهمة |

> **قيد تطويري قائم:** لا تُضاف تخصصات هندسية جديدة (Civil وغيرها) قبل نجاح التوافق الرسمي على Linux والحصول على أول نتيجة حقيقية.

---

## 6. بيئة التشغيل الحالية (لقطة 24 ديسمبر 2026)

**البيئة الأساسية: خادم Ubuntu Server مستقل `mubark`**

| العنصر | القيمة |
|--------|--------|
| نظام التشغيل | Ubuntu 26.04.1 LTS، kernel `7.0.0-30-generic`، x86_64 — HP Z230 SFF Workstation |
| المعالج / الذاكرة | Intel Core i5-4590 (4 أنوية)؛ 9.0 GiB RAM + 4.0 GiB Swap (متاح ~7.6 GiB) |
| مساحة القرص | `/` 57G، مستخدم 12G، **43G حرة** بعد بناء الصور |
| Docker | Ubuntu `docker.io` 29.1.3 + `docker-buildx` 0.30.1 + `docker-compose-v2` 2.40.3؛ `mubark` في مجموعة `docker` |
| صور Docker على الخادم | `python:3.12-slim` (`df5f432edede`، 180 MB)، `plebench-builder:5f1332de50594db5` (1.13 GB)، `plebench-serve:34d78ea2e08d5389` (1.41 GB، من Run S1) |
| أدوات الخادم | `uv 0.14.0` في `/home/mubark/.local/bin/uv`؛ Python 3.14.4 لـ kit؛ git؛ curl |
| نسخة kit الرسمية | `/home/mubark/ple` عند commit `40357c9` (نظيفة دون تعديل) |
| نسخة المستودع | `/home/mubark/ple-engineering-agent` عند commit `84a809d` (50 ملفاً، شجرة نظيفة، 6 commits، GitHub Private) |
| mock proxy | يعمل خارج المستودع في `/home/mubark/ple_test_harness/mock_model_proxy.py` على المنفذ 4000؛ `LOG_PATH=/home/mubark/ple_test_harness/mock_requests.log`؛ الحاويات تصل عبر `host.docker.internal:4000` → `172.17.0.1:4000` |
| `local.env` | `/home/mubark/local.env` (chmod 600، غير متتبع) — قيم مؤقتة لـ mock proxy فقط |
| `HF_TOKEN` / اعتماد نموذج حقيقي | ❌ غير متوفرين |
| أمان | كلمة مرور الخادم ضعيفة/مُشاركة في المحادثة — يُوصى بتغييرها وإعداد مفتاح SSH؛ لم تُكتب في المستودع أو التقارير |

**بيئة التطوير المحلية (Windows + WSL2) — دليل تاريخي/احتياطي:**

| العنصر | القيمة |
|--------|--------|
| نظام التشغيل | Windows (Win32) + WSL2 `Ubuntu-24.04` (Ubuntu 24.04.5 LTS، kernel `6.18.58.1-microsoft-standard-WSL2`) على `F:\WSL\Ubuntu` |
| Docker | Docker Desktop 29.10.1؛ بيانات Docker على `F:\DockerData\disk\docker_data.vhdx` (~4.2 GB)؛ الصور: `python:3.12-slim`، `plebench-builder:5f1332de50594db5`، `plebench-serve:c71fb8c95c26c1ef` (Windows تاريخي)، `plebench-serve:5d347bdb0d4b91fd` (WSL Run L1) |
| نسخة kit الرسمية | `/root/ple` عند commit `40357c9` (نظيفة دون تعديل)؛ نسخة الاختبار `/root/entry-copy@efd9ff4` |
| `local.env` | `E:\claim\local.env` — قيم mock مؤقتة فقط، خارج المستودع |
| `HF_TOKEN` / اعتماد نموذج حقيقي | ❌ غير متوفرين |

---

## 7. سجل الأدلة (Evidence Log)

| التاريخ | الحدث | الدليل | التصنيف |
|---------|-------|--------|---------|
| 23 Dec 2026 | اختبارات محلية تخليقية (agent loop / e2e / cost) | `reports/TEST_RESULTS.md` | Infrastructure (synthetic) |
| 23 Dec 2026 | فحص بروتوكول محلي بدون Docker (Smoke + MCP + Cancel) | `reports/PROTOCOL_TEST_RESULTS.md` | Infrastructure (plumbing) |
| 23 Dec 2026 | Windows-hosted `kit check` Run 8 على commit `8e2731a`: 8 مراحل PASS + `artifacts` WARN، `ready=false` | `reports/KIT_CHECK_RESULTS.md`، `E:\claim\test_harness\kitcheck_run8.out.log`، `C:\Users\El_Bostan\.cache\plebench\ple-engineering-agent\check.json` | Infrastructure (plumbing only — تاريخي وغير رسمي) |
| 23 Dec 2026 | حفظ التقارير والالتزام المحلي | commit `0327e46` (بدون push) | Documentation |
| 23 Dec 2026 | تقرير الحالة المستقل | commit `efd9ff4` (بدون push) | Documentation |
| 23 Dec 2026 | تنظيف مساحة القرص: سلة محذوفات F: (~0.98 GB)، ذاكرة uv (~3.11 GB → ~85 MB)، npm (~0.83 GB)، pip (~0.3 GB) | مخرجات PowerShell في الجلسة ولقطة `E:\claim\test_harness\env_verification.log` | Environment |
| 23 Dec 2026 | إصلاح/نقل Docker Desktop: إعادة تهيئة data disk، نقله إلى `F:\DockerData\disk` عبر Junction، استعادة الصور بنفس المعرفات، التحقق بـ `docker run python:3.12-slim` (Windows وداخل Ubuntu) | `E:\claim\test_harness\env_verification.log` | Infrastructure (environment) |
| 23 Dec 2026 | تثبيت WSL2 Ubuntu-24.04 على `F:\WSL\Ubuntu` + تفعيل تكامل Docker معها + التحقق من الشبكة إلى mock proxy (`host.docker.internal:4000`) | `wsl_ubuntu_install.out.log`، `ubuntu_probe.sh`، `ubuntu_netcheck.sh`، `env_verification.log` | Infrastructure (environment) |
| 23 Dec 2026 | تثبيت `uv 0.14.0` واستنساخ kit الرسمي النظيف `/root/ple@40357c9` ونسخة الدخول `/root/entry-copy@efd9ff4` | `ubuntu_setup_kit.sh`، `env_verification.log` | Infrastructure |
| 23 Dec 2026 | **Official Linux `kit check` Run L1** (kit رسمي نظيف غير معدّل + mock proxy): 8 مراحل PASS + `artifacts` WARN، `KIT_EXIT=0` | `reports/KIT_CHECK_RESULTS.md`، `E:\claim\test_harness\kitcheck_linux_run1.out.log`، `E:\claim\test_harness\kitcheck_linux_check.json`، `E:\claim\test_harness\ubuntu_kitcheck_linux.sh`، commit المفحوص `efd9ff4` | Infrastructure (plumbing only — ليس رسمياً) |
| 23 Dec 2026 | تحديث التقارير والالتزام المحلي | commit التوثيق اللاحق على `main` (بدون push) | Documentation |
| 23 Dec 2026 | إنشاء مستودع GitHub خاص `MohameMubark/ple-engineering-agent` ودفع `main` عند commit `84a809d` | `git ls-remote origin` → `84a809daf94acdf21ec4db03354e06fcbdac3562 refs/heads/main`؛ 50 ملفاً | Infrastructure (GitHub) |
| 24 Dec 2026 | تجهيز خادم Ubuntu Server مستقل `mubark`: تثبيت `docker.io 29.1.3` + `docker-buildx` + `docker-compose-v2` + `uv 0.14.0`، استنساخ `google-research/ple@40357c9` نظيف إلى `/home/mubark/ple`، استنساخ المستودع إلى `/home/mubark/ple-engineering-agent@84a809d` (50 ملفاً، نظيف)، إعداد mock proxy خارج المستودع والتحقق من وصول الحاوية إلى `host.docker.internal:4000` | مخرجات SSH في الجلسة؛ `git ls-remote`؛ `docker run --rm python:3.12-slim` → `server-docker-ok` | Infrastructure (environment) |
| 24 Dec 2026 | **Official Ubuntu Server `kit check` Run S1** (خادم `mubark`، kit رسمي نظيف `/home/mubark/ple@40357c9`، Docker 29.1.3، mock proxy خارج المستودع، commit `84a809d`): 8 مراحل PASS + `artifacts` WARN، `KIT_EXIT=0`، `ready=false` | `reports/KIT_CHECK_RESULTS.md`، `E:\claim\test_harness\kitcheck_server_run1.out.log`، `E:\claim\test_harness\kitcheck_server_check.json`، `E:\claim\test_harness\kitcheck_server_mock_requests.log` | Infrastructure (plumbing only — ليس رسمياً) |
| 24 Dec 2026 | تحديث التقارير بهذه النتيجة والالتزام والدفع إلى GitHub | commit التوثيق اللاحق على `main` (مدفوع إلى `origin`) | Documentation |

**لا توجد إدخالات بعد في:** Real Model Tests، Engineering Task Tests، Official Grading Results.

---

## 8. قاعدة تحديث هذا التقرير

1. أي مرحلة لا تُرقّى إلى ✅ إلا بعد إضافة **أمر التشغيل + مسار السجل/المخرج + commit** في سجل الأدلة.
2. تُفصل النتائج دائماً بين الأقسام الأربعة ولا يُسمح بخلط بلومبينغ mock مع اختبار نموذج حقيقي.
3. تُمنع أي أرقام/درجات مُفترضة؛ النتائج الرسمية فقط من ملفات `eval/run.py`.
4. تُذكر القيود الحالية (الذاكرة 9 GiB، المساحة 43G حرة على `/`، الاعتماد، `HF_TOKEN`) في قسم البيئة عند كل تحديث.
