# AUDIT_REPORT.md — PLE Engineering Agent Code & Compliance Audit

**المشروع:** E:\claim\ple-engineering-agent  
**التاريخ:** 4 ديسمبر 2026  
**المُقيِّم:** وكيل البرمجة  
**الحالة:** المسودة الأولى —requiring acción قبل التسليم الرسمي

---

## 1. ملخص تنفيذي

تم مراجعة جميع ملفات المشروع المصدرية (22 ملف Python + ملفات إعداد). المشروع في مرحلة **أولى قابلة للاختبار محليًا، وليس جاهزًا للتسليم النهائي للمسابقة**. تم تحديد 18 مشكلة، منها 7 حرجة تمنع تشغيل Official Kit Check بنجاح.

| درجة الخطورة | العدد | أمثلة |
|--------------|-------|-------|
| حرجة (Critical) | 7 | مسارات الاستيراد، نقطة الدخول serve.py، الاستيرادات الدائرية، absent Word/Email |
| عالية (High) | 5 | إدارة الوقت، اكتشاف الأدوات الديناميكي، كتابة الملفات المسلمة، قراءة task.toml |
| متوسطة (Medium) | 4 | اختبار الأدوات، eval() الأمني، تقارير Word، مصادقة IFC |
| منخفضة (Low) | 2 | توثيق، naming conventions |

---

## 2. المشاكل الحرجة (Critical) — يجب إصلاحها قبل Phase 7

### C1. مسارات الاستيراد غير صحيحة (Import Paths)

**الملفات المتأثرة:** ple_agent.py, core/executor.py, serve.py

ple_agent.py يستورد from core.planner import ... ولكن عند تشغيل المشروع من جذر المجلد، بايثون لا يجد الحزمة core إلا إذا كان جذر المشروع في sys.path. نفس المشكلة في serve.py الذي يستورد from ple_agent import PLEEngineeringAgent.

**التأثير:** فشل فوري عند تشغيل الوكيل أو السيرفر.

**الإصلاح المطلوب:** إضافة sys.path أو تحويل الاستيرادات إلى Relative imports، مع ضمان عمل الوحدة كمكوّن مستقل وكجزء من الحزمة.

### C2. نقطة دخول السيرفر غير صحيحة (serve.py entry point)

**الملف:** submission.yaml السطر 13-14 يعلن serve.module: serve و serve.app: app.

**المشكلة:** serve.py لا يحتوي على متغير名为 app. يحتوي على كلاس PLEAgentServer ودالة main(). أداة المسابقة الرسمية (kit) تتوقع كائن تطبيق (application object) يمكن استدعاؤه.

**التأثير:** فشل kit check فورًا لأن نقطة الدخول غير موجودة.

**الإصلاح المطلوب:** إضافة متغير app في serve.py يمكن لل kit استدعاؤه (مثلاً مثيل من PLEAgentServer أو دالة WSGI/ASGI متوافقة).

### C3. استيرادات دائرية (Circular Import)

**الملفات:** core/executor.py → core/reviewer.py → core/executor.py

executor.py يعرف ReviewIssue و ReviewResult محليًا، ثم reviewer.py يستوردهما من executor.py. هذا يعمل حاليًا ولكن هشة وقد تتعطل عند إضافة المزيد من الاستيرادات.

**الإصلاح المطلوب:** نقل ReviewIssue و ReviewResult إلى وحدة منفصلة (مثلاً core/types.py) واستيرادهما من هناك.

### C4. غياب قارئ ومولّد مستندات Word

**المتطلب (Phase 3):** مهام Rubric و Checks-Judge تتطلب إنتاج مذكرات Word (.docx) وقراءة مراسلات Word.

**الحالة الحالية:** لا يوجد word_reader.py ولا word_generator.py. report_generator في executor.py يُرجع {"memo": "placeholder"} فقط.

**التأثير:** جميع المهام التي تتطلب تسليم Word ستفشل (رُباعية المهام: rubric = 13، checks-judge = 4).

### C5. غياب قارئ البريد الإلكتروني (Email)

**المتطلب (Phase 3):** مهام عديدة تحتوي على مراسلات EML/Outlook كجزء من إدخالات المهمة.

**الحالة الحالية:** لا يوجد email_reader.py.

### C6. cad_reader.py مجرد مسح للملفات، لا تحليل IFC حقيقي

**المتطلب (Phase 3 و 05):** قراءة هندسة IFC، الخصائص، الكميات، العلاقات الفراغية، والكشف عن التعارضات.

**الحالة الحالية:** read_ifc() يتطلب ifcopenshell (غير مثبت) و read_directory() merely يقيس أحجام الملفات.

### C7. غياب كتابة الملفات المسلمة إلى القرص (Deliverable File Writing)

**الملف:** ple_agent.py دالة _package_deliverables() تُرجع محتوى المخرجات كقائمة من DeliverableResult ولكن لا تكتب أي ملف إلى القرص.

**المتطلب:** أداة المسابقة تتوقع أن يُكتب كل deliverable إلى المسار المحدد داخل حاوية المهمة (task container) قبل التسليم.

**التأثير:** حتى لو أنتج الوكيل المحتوى الصحيح، لن يُسجّل كملف مسلمة ولن يُقيّم.

---

## 3. المشاكل عالية الخطورة (High)

### H1. لا توجد إدارة لميزانية الوقت (Time Budget)

**المتطلب:** كل مهمة مهلة 6 ساعات (21600 ثانية). يجب على الوكيل مراقبة وقته وإلغاء المهمة إذا اقترب من الحد.

**الحالة:** لا يوجد أي منطق لمراقبة الوقت أو الإلغاء التلقائي.

### H2. لا يوجد اكتشاف أدوات ديناميكي (Dynamic Tool Discovery)

**الحالة:** TaskExecutor._run_step() يستخدم سلسلة if-elif ثابتة لكل أداة. لا يمكن إضافة أداة جديدة دون تعديل الكود.

**المتطلب:** النظام يجب أن يكتشف الأدوات المتاحة تلقائيًا ويسمح للنموذج باختيارها.

### H3. لا قراءة لملف task.toml

**المتطلب:** كل مهمة في حاوية PLE تحتوي على task.toml يحدد نوع التقييم (checks/rubric/checks-judge)، الملفات المسلمة، المهلة الزمنية، ومتطلبات الشبكة.

**الحالة:** TaskPlanner يستنبط نوع التقييم من كلمات مفتاحية في instruction.md فقط، ولا يقرأ task.toml.

### H4. لا إدارة للسياق أو الإلغاء (Context Management & Cancellation)

**المتطلب:** إذا نفذ السياق (context length) أو حدث خطأ في المزود، يجب التعامل معه بسلاسة وإمكانية إعادة المحاولة.

**الحالة:** لا يوجد منطق إلغاء أو إدارة سياق.

### H5. Calculator.compute يستخدم eval()

**المخاطرة:** تنفيذ تعبيرات عبر eval()即使 مع __builtins__ فارغ لا يزال يشكل خطر أمني إذا venivano تعبيرات من مصادر غير موثوقة.

**التأثير:** مشكلة أمنية محتملة، وهشاشة في تقييم التعبيرات الهندسية المعقدة.

---

## 4. المشاكل متوسطة الخطورة (Medium)

### M1. عدم وجود اختبارات للأدوات الأخرى

**الحالة:** يوجد اختبار واحد فقط (test_cost_estimation.py). لا توجد اختبارات لـ ExcelReader, PDFReader, Calculator, CADReader.

### M2. لا تقارير Word حقيقية

**الحالة:** report_generator يُرجع placeholder. لا يوجد generating لمستندات Word احترافية.

### M3. submission.yaml يعلن نموذجًا قد لا يكون معتمدًا

**المحتوى:** model.id: gemini-4-argon

**ملاحظة:** يجب التحقق من قائمة النماذج المعتمدة في docs/models.md في مستودع Google PLE الرسمي قبل التسليم.

### M4. لا تتبع استخدام الرموز (Token Usage) ولا التكلفة

**المتطلب (Phase 6):** تتبع استهلاك الرموز والزمن لكل مهمة.

---

## 5. الامتثال لقواعد المسابقة (Compliance)

| القاعدة | الحالة | ملاحظات |
|-------|-------|---------|
|禁止 hard-coded task answers | ✅ erfüllt | لم يتم العثور على بيانات Desert Sage Ranch أو إجابات محددة للمهام |
|禁止 access to graders/hidden tests | ✅ erfüllt | لا يوجد كود يصل إلى ملفات التقييم |
|禁止 precomputed answers per task ID | ✅ erfüllt | لا توجيه خاص بـ task_id في الكود |
| نموذج معتمد للتسليم النهائي | ⚠️ تحت المراجعة | gemini-4-argon يحتاج التحقق من القائمة الرسمية |
| لا Komisarios مفروضة | ✅ erfüllt | لا توجد |
| بيئة Docker متوافقة | ⚠️ غير مختبر | يحتاج kit check فعلي |

**تأكيد:** لا توجد مراجع لمشروع "Desert Sage Ranch" في الكود الحالي. جميع دوال تقدير التكاليف عامة وتقبل البيانات كمعاملات.

---

## 6. قائمة الملفات المدققة

| الملف | الحالة | المشاكل |
|------|--------|---------|
| serve.py | ❌ crítica | لا يوجد app، استيرادات مطلقة |
| ple_agent.py | ⚠️ عالية | لا يكتب ملفات المسلمة، استيرادات مطلقة |
| core/planner.py | ⚠️ عالية | لا يقرأ task.toml، تخطيط تهديفي فقط |
| core/executor.py | ❌ crítica | استيراد دائري، أدوات ثابتة، لا Time budget |
| core/reviewer.py | ⚠️ عالية | استيراد من executor (دائري)، فحص أساسي فقط |
| core/memory.py | ✅ جيد | بسيط ويعمل |
| tools/excel_reader.py | ⚠️ متوسطة | لا يدعم الصيغ (formulas)، الخلايا المدمجة |
| tools/pdf_reader.py | ⚠️ متوسطة | لا يدعم المستندات الممسوحة ضوئيًا (scanned) |
| tools/calculator.py | ⚠️ عالية | eval() security |
| tools/cad_reader.py | ❌ crítica | لا IFC حقيقي |
| specialists/cost_estimation/__init__.py | ✅ جيد | عام وآمن |
| specialists/civil/structural/electrical/mechanical | ⚠️ منخفضة | ملفات فارغة (placeholders) |
| submission.yaml | ⚠️ عالية | app غير موجود، نموذج غير مؤكد |
| tests/test_cost_estimation.py | ✅ جيد | يغطي cost_estimation فقط |

---

## 7. خطة الإصلاح الأولوية (1-7)

| الأولوية | المشكلة | الملف | الإجراء |
|----------|---------|-------|--------|
| 1 | C2 — serve.py app entry point | serve.py | إضافة متغير app متوافق مع kit |
| 2 | C1 — Import paths | جميع الملفات | إصلاح استيرادات Python |
| 3 | C3 — Circular import | core/*.py | نقل الأنواع إلى core/types.py |
| 4 | C7 — Deliverable file writing | ple_agent.py | كتابة الملفات إلى القرص |
| 5 | C4 — Word reader/generator | tools/word_reader.py, tools/word_generator.py | إضافة دعم Word |
| 6 | C5 — Email reader | tools/email_reader.py | إضافة دعم EML/Outlook |
| 7 | C6 — IFC support | tools/cad_reader.py | تثبيت ifcopenshell وإضافة تحليل IFC |

---

## 8. المخرجات المطلوبة (Final Outputs)

| المخرج | الحالة |
|--------|--------|
| AUDIT_REPORT.md | ✅ هذا الملف |
| DEVELOPMENT_STATUS.md | ⏳ في Phase 2 |
| TEST_RESULTS.md | ⏳ في Phase 5 |
| run_dev.py | ⏳ في Phase 6 |
| README.md محدث | ⏳ في Phase 8 |
| قائمة الامتثال للمنافسة | ✅ القسم 6 أعلاه |
| قائمة المعوقات ذات الأولوية | ✅ القسم 7 أعلاه |

---

## 9. الخطوة التالية الموصى بها

بدء Phase 2 — Core Integration مع إصلاح المشاكل C1, C2, C3, C7 أولاً، لأن دونها لا يمكن تشغيل أي مهمة.
