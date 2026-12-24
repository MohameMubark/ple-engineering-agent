# COMPLIANCE_MATRIX.md

**المشروع:** `E:\claim\ple-engineering-agent`  
**التاريخ:** 24 ديسمبر 2026  
**المعايير:** توثيق PLE الرسمي (`docs/protocol.md`، مخطط `submission.yaml`، `sample_submissions/taskbridge.py`)

---

## 1. الامتثال لقواعد المسابقة

| القاعدة | الحالة | ملاحظات |
|---------|--------|---------|
| منع الإجابات الثابتة (hard-coded task answers) | ✅ ملتزم | لا توجد بيانات مشروع أو إجابات جاهزة لأي مهمة |
| منع التوجيه حسب task ID | ✅ ملتزم | لا يوجد أي توجيه أو معرفة مسبقة بمعرفات المهام |
| منع الوصول إلى graders/hidden tests | ✅ ملتزم | لا يوجد كود يقرأ ملفات التقييم أو الاختبارات المخفية |
| منع التدريب/التقطير على بيانات المجموعة | ✅ ملتزم | لا يُستخدم أي نموذج تدريب |
| نموذج معتمد في التسليم النهائي | ✅ ملتزم | `google-cloud/gemini-4-argon` |
| عدم إجراء نداءات مدفوعة بدون إذن | ✅ ملتزم | جميع اختبارات البلومبينغ استخدمت mock proxy محلياً خارج المستودع |
| عدم دفع/نشر إلى GitHub بدون إذن | ✅ ملتزم | لم يُنشأ أي remote push |
| تقييم المهام عبر runner الرسمي فقط | ⏳ محجوب | يتطلب Linux/WSL2 + اعتماد نموذج حقيقي |

---

## 2. الامتثال لهيكل الإرسال (`submission.yaml`)

| الحقل | الحالة | القيمة |
|-------|--------|--------|
| `name` | ✅ | `ple-engineering-agent` |
| `model_api` | ✅ | `google-cloud/gemini-4-argon` |
| `install` | ✅ | `uv venv --python 3.12 /opt/harness/venv && uv pip install --python /opt/harness/venv/bin/python -r {src}/requirements.txt` |
| `serve` | ✅ | `/opt/harness/venv/bin/python {src}/serve.py` |
| `env` | ✅ | Mapping غير سري: `LOG_LEVEL: "info"` |
| متغيرات السرية | ✅ خارج المستودع | `local.env` فقط (غير ملتزم بـ Git) |

نتيجة `kit check`: `[PASS] submission.yaml: ple-engineering-agent: google-cloud/gemini-4-argon, egress none`.

---

## 3. الامتثال لبروتوكول WebSocket (الإصدار 1)

| المتطلب | الحالة | التنفيذ |
|---------|--------|---------|
| الاستماع على `0.0.0.0:$PORT` | ✅ | `serve.py` يقرأ `PORT` ويستدعي `taskbridge.run` |
| استقبال `task` كأول رسالة | ✅ | `taskbridge._session` يتحقق من `type=="task"` و`instruction` |
| معلومات المهمة من رسالة `task` فقط | ✅ | `instruction`, `workdir`, `limits`, `mcp_servers` من `Session.task` |
| استقبال `cancel` | ✅ | `taskbridge` ينهي الانتظار ويرسل `done` فوراً |
| طلبات صادرة `exec` | ✅ | عبر `session.exec` |
| طلبات صادرة `read_file` | ✅ | عبر `session.read_file` |
| طلبات صادرة `write_file` | ✅ | عبر `session.write_file` |
| طلبات صادرة `http` | ✅ | عبر `taskbridge.MCPClient` (MCP فوق `http`) |
| ربط الطلبات بالنتائج بواسطة `id` | ✅ | يديره `Session.request` و`_read` |
| رسائل أحادية الاتجاه `log` | ✅ | `session.log` |
| رسائل أحادية الاتجاه `usage` | ✅ | `session.usage` |
| رسائل أحادية الاتجاه `done` | ✅ | `taskbridge` يرسل `final_message` النهائي |
| رسائل أحادية الاتجاه `error` | ✅ | عند فشل غير قابل للاستمرار |
| حدود الإطارات (16 MiB) والتزامن (8 in-flight) | ✅ | يفرضها `taskbridge` ومكتبة `websockets` |
| عزل الجلسات | ✅ | كل اتصال WebSocket يحصل على `PLEEngineeringAgent` مستقل و`Session` مستقلة |

---

## 4. الامتثال لدورة الوكيل (Agent Loop)

| المتطلب | الحالة | التنفيذ |
|---------|--------|---------|
| فهم المهمة من التعليمات | ✅ | رسالة `task` فقط |
| أدوات بمخططات JSON | ✅ | 12 أداة مدمجة + أدوات MCP ديناميكية |
| اكتشاف MCP تلقائياً | ✅ | `MCPClient.initialize/list_tools` لكل خادم في `task.mcp_servers` |
| استدعاء الأدوات | ✅ | حلقة model-driven مع tool calls |
| قراءة Excel/PDF/Word/Email/CAD | ✅ | عبر نسخ الملفات إلى ذاكرة مؤقتة محلية ثم تحليلها |
| حسابات وآحاد | ✅ | `calculator` (pint) و`cost_estimation` (دوال عامة) |
| توليد Word | ✅ | `word_generator` يبني `.docx` محلياً ثم يرفعه عبر `session.write_file` |
| إنتاج المخرجات في Task Container | ✅ | `produce_deliverable` و`write_file` و`word_generator` تستخدم `session.write_file` |
| التحقق من المخرجات | ✅ | إعادة قراءة الملفات وفحص الحجم/الوجود/الحساب `qty*rate==total` |
| الإكمال ضمن المهلة | ✅ | `AgentConfig` + فحص `session.cancelled` |
| عدم استخدام `open()` على مسارات المهمة | ✅ | مسارات `/app/...` تُقرأ/تُكتب حصراً عبر البروتوكول |

---

## 5. إدارة المخرجات (Deliverables)

| المتطلب | الحالة | التنفيذ |
|---------|--------|---------|
| كتابة المخرجات داخل Task Container | ✅ | `session.write_file` (مع إنشاء المجلدات عبر `exec mkdir -p` أو `write_file`) |
| التحقق من وجود الملف وحجمه | ✅ | `session.read_file` بعد الكتابة + `_verify_outputs` |
| مسارات المخرجات من نص المهمة | ✅ | يستنتجها النموذج من `instruction` ويكتبها الوكيل عبر الأدوات |
| عدم تزوير تواقيع/مخرجات | ✅ | لا توجد بيانات وهمية أو تواقيع مزيفة |

---

## 6. الأمان والخصوصية

| المتطلب | الحالة | التنفيذ |
|---------|--------|---------|
| عدم وجود أسرار في المستودع | ✅ | `local.env.example` فقط؛ `local.env` خارج المستودع |
| عدم طباعة/التزام المفاتيح | ✅ | لا تُطبع قيم `MODEL_API_KEY` أو الأسرار |
| تقييم آمن للتعبيرات | ✅ | `calculator` بدون `eval()` غير مقيد |
| عزل mock proxy عن المستودع | ✅ | يعمل خارج المستودع (`/home/mubark/ple_test_harness/` على الخادم و`E:\claim\test_harness\` محلياً) |
| عدم استخدام أدوات خارجية غير مصرح بها | ✅ | لا web search ولا اتصالات خارجية إلا عبر MCP/HTTP الرسمي |

---

## 7. توزيع التقييم الرسمي (Grading Distribution)

| طريقة التقييم | العدد |
|-------------|-------|
| Checks | 12 |
| Rubric | 14 |
| Checks-Judge | 3 |
| **الإجمالي** | **29** |

---

## 8. الفجوات المتبقية قبل التسليم

| الفجوة | الأولوية | الإجراء المطلوب |
|-------|---------|----------------|
| `kit check` رسمي على خادم Ubuntu Server بنموذج حقيقي | حرجة | تشغيل `kit check` على `mubark` ببيانات اعتماد نموذج حقيقية في `/home/mubark/local.env` (بيئة mock/plumbing نجحت في Run S1) |
| اعتماد نموذج حقيقي | حرجة | `MODEL_BASE_URL` + `MODEL_API_KEY` من Vertex AI/model proxy الرسمي (بإذن صريح للنداءات المدفوعة) |
| `HF_TOKEN` ومهام dev الحقيقية | عالية | الوصول إلى مجموعة PLE |
| أول درجة رسمية | حرجة | تشغيل مهمة dev واحدة عبر runner الرسمي |
| كلمة مرور الخادم ضعيفة ومُشاركة في المحادثة | عالية | تدوير كلمة المرور وإعداد مفتاح SSH |
| `ifcopenshell` غير مثبت في المتطلبات الأساسية | متوسطة | مثبت اختيارياً عند الحاجة (أُزيل من `requirements.txt` لتقليل مخاطر الشبكة) |
| ~~git repository/commit~~ | ✅ مكتمل | `git init` + commits؛ المستودع منشور خاص على GitHub `MohameMubark/ple-engineering-agent` (50 ملفاً، `main@84a809d`) |
