// Small dependency-free bilingual layer (Arabic / English).
// The Quran text itself always stays Arabic/RTL; the UI chrome switches.

const STORAGE_KEY = "ann_ui_lang";

const STRINGS = {
  ar: {
    "app.title": "منصة تحرير التلاوات",
    "app.subtitle": "مساحة تجريبية لتحرير أخطاء التلاوة — quran-transcript",
    "lang.english": "English",
    "lang.arabic": "العربية",
    "lang.switchToEnglish": "التبديل إلى الإنجليزية",
    "lang.switchToArabic": "التبديل إلى العربية",

    "cat.insert": "إضافة",
    "cat.delete": "حذف",
    "cat.replace": "استبدال",
    "cat.tashkeel": "تشكيل",
    "cat.tajweed": "تجويد",
    "cat.sifat": "صفات",

    "loading.title": "جارٍ تجهيز مساحة العمل…",
    "loading.manifest": "تحميل بيانات النسخة…",
    "loading.pyodide": "تحميل بيئة بايثون (Pyodide)…",
    "loading.numpy": "تحميل numpy…",
    "loading.micropip": "تحميل micropip…",
    "loading.pydantic": "تحميل pydantic…",
    "loading.deps": "تثبيت الاعتماديات داخل المتصفح…",
    "loading.wheel": "تثبيت نسخة quran-transcript الحالية…",
    "loading.shim": "تجهيز بديل Levenshtein النقي…",
    "loading.python": "تهيئة محرك التوليد الصوتي…",
    "loading.ready": "جاهز",
    "loading.failed": "فشل التحميل: {message}",

    "status.ready": "quran-transcript {version} يعمل داخل المتصفح",
    "status.computing": "جارٍ حساب النص الصوتي والقواعد…",

    "controls.title": "الآية والمقطع",
    "controls.sura": "السورة",
    "controls.aya": "الآية",
    "controls.fromWord": "من الكلمة",
    "controls.toWord": "إلى الكلمة",
    "controls.resetSpan": "كامل الآية",
    "controls.rangeSummary": "الكلمات {from}–{to} من {total}",
    "controls.hint":
      "انقر على أي حرف في النص العثماني لإضافة ملاحظة، أو انقر على مجموعة صوتية لمراجعة صفاتها.",

    "audio.title": "التسجيل الصوتي",
    "audio.loadFile": "اختر ملفًا صوتيًا",
    "audio.urlPlaceholder": "أو ألصق رابط ملف صوتي…",
    "audio.loadUrl": "تحميل الرابط",
    "audio.speed": "سرعة التشغيل",
    "audio.none": "لم يتم تحميل تسجيل بعد",
    "audio.loaded": "التسجيل: {name}",
    "audio.error": "تعذّر تحميل الصوت: {message}",
    "audio.fileError": "تعذّر فتح الملف الصوتي: {message}",

    "moshaf.summary": "إعدادات المصحف والقراءة",
    "moshaf.note":
      "تُستخدم هذه الإعدادات عند توليد النص الصوتي المرجعي وقواعد التجويد.",
    "moshaf.basic": "أساسي",
    "moshaf.advanced": "متقدم ({n} حقول)",
    "moshaf.reset": "استعادة الافتراضي",
    "moshaf.auto": "تلقائي",

    "text.uthmaniTitle": "النص العثماني",
    "text.phoneticTitle": "المقاطع الصوتية والصفات",
    "text.phoneticHint": "كل مجموعة صوتية قابلة للنقر",
    "text.groupCount": "{n} مجموعة",
    "highlight.warn":
      "هذا المتصفح لا يدعم CSS Custom Highlight API، لذا لن تظهر التظليلات الدقيقة داخل النص. ستظهر الملاحظات في القائمة الجانبية.",

    "menu.letter": "الحرف: {letter}",
    "menu.letterLabel": "الحرف المحدد",
    "menu.insert": "إضافة صوت",
    "menu.insertDesc": "سُمع صوت زائد",
    "menu.delete": "حذف حرف",
    "menu.deleteDesc": "حُذف هذا الحرف",
    "menu.replace": "استبدال الصوت",
    "menu.replaceDesc": "تُلفظ بصوت مختلف",
    "menu.tashkeel": "خطأ في الحركة",
    "menu.tashkeelDesc": "تغيّرت حركة الحرف",
    "menu.tajweed": "قاعدة تجويد",
    "menu.tajweedDesc": "خطأ في حكم تجويدي",
    "menu.sifat": "صفات الحرف",
    "menu.sifatDesc": "تغيير في صفات الحرف",
    "menu.close": "إغلاق",

    "ann.title": "الملاحظات ({n})",
    "ann.empty":
      "لا توجد ملاحظات بعد. انقر على حرف في النص العثماني للبدء.",
    "ann.clearAll": "مسح الكل",
    "ann.clearConfirm": "هل تريد مسح جميع الملاحظات في هذا المقطع؟",
    "ann.export": "تصدير JSON",
    "ann.remove": "حذف الملاحظة",
    "ann.added": "أُضيفت الملاحظة.",

    "card.insertedBefore": "إضافة صوت قبل الحرف «{letter}»",
    "card.insertedAfter": "إضافة صوت بعد الحرف «{letter}»",
    "card.deletedLetter": "حُذف الحرف «{letter}»",
    "card.heard": "المسموع",
    "card.expected": "المتوقع",
    "card.replacedExpected": "المتوقع: {expected}",
    "card.replacedHeard": "المسموع بدلًا منه: {heard}",
    "card.count": "العدد المسموع: {count} · المتوقع: {expected}",
    "card.countNoExpected": "العدد المسموع: {count}",
    "card.alternative": "البديل المسموع: {label}",
    "card.rule": "القاعدة: {name}",
    "card.sifatGroup": "المجموعة الصوتية: {group}",
    "card.sifatChange": "{field}: من «{expected}» إلى «{heard}»",

    "dialog.cancel": "إلغاء",
    "dialog.add": "إضافة الملاحظة",
    "dialog.close": "إغلاق",

    "insert.title": "تسجيل صوت مُضاف",
    "insert.desc": "اختر موضع الإضافة ثم الأصوات التي سُمعت.",
    "insert.anchor": "موضع الإضافة",
    "insert.before": "قبل الحرف",
    "insert.after": "بعد الحرف",
    "insert.heardLabel": "الأصوات المسموعة",
    "insert.needPhoneme": "اختر صوتًا واحدًا على الأقل.",

    "replace.title": "تسجيل استبدال صوتي",
    "replace.desc": "قارن الصوت المتوقع للحرف بالصوت الذي سُمع بدلًا منه.",
    "replace.expected": "المتوقع لهذا الحرف",
    "replace.expectedNone":
      "لا توجد مجموعة صوتية مرتبطة بهذا الحرف (قد يكون مهمَلًا في الوصل).",
    "replace.heard": "الصوت المسموع بدلًا منه",
    "replace.needPhoneme": "اختر صوتًا واحدًا على الأقل كبديل مسموع.",

    "tashkeel.title": "تسجيل خطأ في الحركة",
    "tashkeel.desc": "اختر الحركة المسموعة بدلًا من الحركة الأصلية للحرف.",
    "tashkeel.original": "الحركة الأصلية",
    "tashkeel.optionsLabel": "الحركة المسموعة (اختر واحدة)",
    "tashkeel.needValue": "اختر الحركة المسموعة.",
    "tashkeel.fatha": "فتحة",
    "tashkeel.dama": "ضمة",
    "tashkeel.kasra": "كسرة",
    "tashkeel.skoon": "سكون",

    "phoneme.search": "ابحث عن صوت…",
    "phoneme.clear": "مسح",
    "phoneme.selected": "الأصوات المختارة",
    "phoneme.empty": "لم يُختر أي صوت بعد",
    "phoneme.noResults": "لا توجد نتائج",

    "tajweed.title": "قواعد التجويد المؤثرة في الحرف",
    "tajweed.desc":
      "نعرض فقط القواعد التي يشمل محورها أو اعتمادياتها هذا الحرف.",
    "tajweed.none": "لا توجد قاعدة تجويد مرتبطة بهذا الحرف.",
    "tajweed.ruleN": "قاعدة {n}",
    "tajweed.affectedSpans": "المواضع المتأثرة (المحور والاعتمادات)",
    "tajweed.optionN": "خيار {n}",
    "tajweed.countLabel": "العدد المسموع (عدد عشري)",
    "tajweed.expectedCount": "العدد المتوقع: {n}",
    "tajweed.alternativeLabel": "أو اختر بديلًا مسموعًا",
    "tajweed.matchPrompt": "اختر ما سُمع بدلًا من القاعدة",
    "tajweed.freeLabel": "الصيغة المسموعة",
    "tajweed.freePlaceholder": "اكتب الصيغة المسموعة…",
    "tajweed.needRule": "اختر قاعدة أولًا.",
    "tajweed.needValue": "أدخل العدد المسموع أو اختر بديلًا.",
    "tajweed.needAlternative": "اختر بديلًا مسموعًا.",
    "tajweed.noOptions":
      "لا توجد خيارات محددة لهذه القاعدة في annotate.py؛ يمكنك كتابة الصيغة المسموعة.",

    "sifat.title": "صفات المجموعة الصوتية",
    "sifat.desc":
      "لكل مجموعة صوتية عشر صفات. غيّر أي صفة إلى القيمة التي سمعتها.",
    "sifat.none": "لا توجد مجموعة صوتية مرتبطة بهذا الحرف.",
    "sifat.group": "المجموعة الصوتية",
    "sifat.mapped": "المقطع العثماني المقابل",
    "sifat.expected": "المتوقع",
    "sifat.heard": "المسموع",
    "sifat.hint": "غيّر صفة واحدة على الأقل ثم أضف الملاحظة.",
    "sifat.needChange": "غيّر صفة واحدة على الأقل عن القيمة المتوقعة.",

    "footer.note":
      "نسخة تجريبية — تعمل بالكامل داخل المتصفح، والإعدادات تُحفظ محليًا.",
  },

  en: {
    "app.title": "Recitation Annotation Studio",
    "app.subtitle":
      "Demo workspace for annotating recitation errors — quran-transcript",
    "lang.english": "English",
    "lang.arabic": "العربية",
    "lang.switchToEnglish": "Switch to English",
    "lang.switchToArabic": "Switch to Arabic",

    "cat.insert": "Insert",
    "cat.delete": "Delete",
    "cat.replace": "Replace",
    "cat.tashkeel": "Tashkeel",
    "cat.tajweed": "Tajweed",
    "cat.sifat": "Sifat",

    "loading.title": "Preparing the workspace…",
    "loading.manifest": "Loading build manifest…",
    "loading.pyodide": "Loading the Python runtime (Pyodide)…",
    "loading.numpy": "Loading numpy…",
    "loading.micropip": "Loading micropip…",
    "loading.pydantic": "Loading pydantic…",
    "loading.deps": "Installing browser dependencies…",
    "loading.wheel": "Installing the current quran-transcript build…",
    "loading.shim": "Preparing the pure-Python Levenshtein shim…",
    "loading.python": "Initializing the phonetic engine…",
    "loading.ready": "Ready",
    "loading.failed": "Loading failed: {message}",

    "status.ready": "quran-transcript {version} is running in the browser",
    "status.computing": "Computing the phonetic script and rules…",

    "controls.title": "Verse & span",
    "controls.sura": "Surah",
    "controls.aya": "Ayah",
    "controls.fromWord": "From word",
    "controls.toWord": "To word",
    "controls.resetSpan": "Whole verse",
    "controls.rangeSummary": "Words {from}–{to} of {total}",
    "controls.hint":
      "Click any letter in the Uthmani text to annotate it, or click a phonetic group to inspect its sifat.",

    "audio.title": "Recitation track",
    "audio.loadFile": "Choose audio file",
    "audio.urlPlaceholder": "Or paste an audio URL…",
    "audio.loadUrl": "Load URL",
    "audio.speed": "Playback speed",
    "audio.none": "No recitation track loaded yet",
    "audio.loaded": "Track: {name}",
    "audio.error": "Could not load audio: {message}",
    "audio.fileError": "Could not open the audio file: {message}",

    "moshaf.summary": "Moshaf & recitation settings",
    "moshaf.note":
      "These settings drive the reference phonetic script and Tajweed rules.",
    "moshaf.basic": "Basic",
    "moshaf.advanced": "Advanced ({n} fields)",
    "moshaf.reset": "Restore defaults",
    "moshaf.auto": "Auto",

    "text.uthmaniTitle": "Uthmani text",
    "text.phoneticTitle": "Phonetic groups & sifat",
    "text.phoneticHint": "Each phonetic group is clickable",
    "text.groupCount": "{n} groups",
    "highlight.warn":
      "This browser does not support the CSS Custom Highlight API, so precise in-text highlights will not show. Annotations still appear in the sidebar.",

    "menu.letter": "Letter: {letter}",
    "menu.letterLabel": "Selected letter",
    "menu.insert": "Insert sound",
    "menu.insertDesc": "An extra sound was heard",
    "menu.delete": "Delete letter",
    "menu.deleteDesc": "This letter was omitted",
    "menu.replace": "Replace sound",
    "menu.replaceDesc": "Pronounced with a different sound",
    "menu.tashkeel": "Tashkeel error",
    "menu.tashkeelDesc": "The letter's vowel changed",
    "menu.tajweed": "Tajweed rule",
    "menu.tajweedDesc": "A Tajweed rule was violated",
    "menu.sifat": "Sifat",
    "menu.sifatDesc": "An articulation attribute changed",
    "menu.close": "Close",

    "ann.title": "Annotations ({n})",
    "ann.empty":
      "No annotations yet. Click a letter in the Uthmani text to start.",
    "ann.clearAll": "Clear all",
    "ann.clearConfirm": "Clear all annotations for this span?",
    "ann.export": "Export JSON",
    "ann.remove": "Remove annotation",
    "ann.added": "Annotation added.",

    "card.insertedBefore": "Inserted sound before letter “{letter}”",
    "card.insertedAfter": "Inserted sound after letter “{letter}”",
    "card.deletedLetter": "Deleted letter “{letter}”",
    "card.heard": "Heard",
    "card.expected": "Expected",
    "card.replacedExpected": "Expected: {expected}",
    "card.replacedHeard": "Heard instead: {heard}",
    "card.count": "Heard count: {count} · Expected: {expected}",
    "card.countNoExpected": "Heard count: {count}",
    "card.alternative": "Heard alternative: {label}",
    "card.rule": "Rule: {name}",
    "card.sifatGroup": "Phonetic group: {group}",
    "card.sifatChange": "{field}: {expected} → {heard}",

    "dialog.cancel": "Cancel",
    "dialog.add": "Add annotation",
    "dialog.close": "Close",

    "insert.title": "Record inserted sound",
    "insert.desc": "Choose the insertion position, then the sounds you heard.",
    "insert.anchor": "Insertion position",
    "insert.before": "Before the letter",
    "insert.after": "After the letter",
    "insert.heardLabel": "Heard sounds",
    "insert.needPhoneme": "Choose at least one phoneme.",

    "replace.title": "Record sound replacement",
    "replace.desc":
      "Compare the letter's expected phoneme group with the sound heard instead.",
    "replace.expected": "Expected for this letter",
    "replace.expectedNone":
      "No phonetic group maps to this letter (it may be elided in connected recitation).",
    "replace.heard": "Heard sound instead",
    "replace.needPhoneme": "Choose at least one phoneme as the heard replacement.",

    "tashkeel.title": "Record a tashkeel error",
    "tashkeel.desc": "Choose the heard vowel instead of the letter's original tashkeel.",
    "tashkeel.original": "Original tashkeel",
    "tashkeel.optionsLabel": "Heard tashkeel (choose one)",
    "tashkeel.needValue": "Choose the heard tashkeel.",
    "tashkeel.fatha": "Fatha",
    "tashkeel.dama": "Damma",
    "tashkeel.kasra": "Kasra",
    "tashkeel.skoon": "Sukoon",

    "phoneme.search": "Search phonemes…",
    "phoneme.clear": "Clear",
    "phoneme.selected": "Selected phonemes",
    "phoneme.empty": "No phonemes selected yet",
    "phoneme.noResults": "No matches",

    "tajweed.title": "Tajweed rules affecting this letter",
    "tajweed.desc":
      "Only rules whose pivot or dependencies include this letter are shown.",
    "tajweed.none": "No Tajweed rule affects this letter.",
    "tajweed.ruleN": "Rule {n}",
    "tajweed.affectedSpans": "Affected spans (pivot + dependencies)",
    "tajweed.optionN": "Option {n}",
    "tajweed.countLabel": "Heard count (decimal)",
    "tajweed.expectedCount": "Expected count: {n}",
    "tajweed.alternativeLabel": "Or choose a heard alternative",
    "tajweed.matchPrompt": "Choose what was heard instead of the rule",
    "tajweed.freeLabel": "Heard form",
    "tajweed.freePlaceholder": "Type the heard form…",
    "tajweed.needRule": "Choose a rule first.",
    "tajweed.needValue": "Enter the heard count or choose an alternative.",
    "tajweed.needAlternative": "Choose a heard alternative.",
    "tajweed.noOptions":
      "No predefined options exist for this rule in annotate.py; you can type the heard form.",

    "sifat.title": "Sifat of the phonetic group",
    "sifat.desc":
      "Each phonetic group has ten sifat. Change any sifat to the value you heard.",
    "sifat.none": "No phonetic group maps to this letter.",
    "sifat.group": "Phonetic group",
    "sifat.mapped": "Mapped Uthmani span",
    "sifat.expected": "Expected",
    "sifat.heard": "Heard",
    "sifat.hint": "Change at least one sifat, then add the annotation.",
    "sifat.needChange": "Change at least one sifat from its expected value.",

    "footer.note":
      "Demo build — runs entirely in the browser; settings are stored locally.",
  },
};

const SURA_NAMES_EN = [
  "Al-Fatihah", "Al-Baqarah", "Ali 'Imran", "An-Nisa", "Al-Ma'idah",
  "Al-An'am", "Al-A'raf", "Al-Anfal", "At-Tawbah", "Yunus",
  "Hud", "Yusuf", "Ar-Ra'd", "Ibrahim", "Al-Hijr",
  "An-Nahl", "Al-Isra", "Al-Kahf", "Maryam", "Taha",
  "Al-Anbya", "Al-Hajj", "Al-Mu'minun", "An-Nur", "Al-Furqan",
  "Ash-Shu'ara", "An-Naml", "Al-Qasas", "Al-'Ankabut", "Ar-Rum",
  "Luqman", "As-Sajdah", "Al-Ahzab", "Saba", "Fatir",
  "Ya-Sin", "As-Saffat", "Sad", "Az-Zumar", "Ghafir",
  "Fussilat", "Ash-Shuraa", "Az-Zukhruf", "Ad-Dukhan", "Al-Jathiyah",
  "Al-Ahqaf", "Muhammad", "Al-Fath", "Al-Hujurat", "Qaf",
  "Adh-Dhariyat", "At-Tur", "An-Najm", "Al-Qamar", "Ar-Rahman",
  "Al-Waqi'ah", "Al-Hadid", "Al-Mujadila", "Al-Hashr", "Al-Mumtahanah",
  "As-Saf", "Al-Jumu'ah", "Al-Munafiqun", "At-Taghabun", "At-Talaq",
  "At-Tahrim", "Al-Mulk", "Al-Qalam", "Al-Haqqah", "Al-Ma'arij",
  "Nuh", "Al-Jinn", "Al-Muzzammil", "Al-Muddaththir", "Al-Qiyamah",
  "Al-Insan", "Al-Mursalat", "An-Naba", "An-Nazi'at", "'Abasa", "At-Takwir",
  "Al-Infitar", "Al-Mutaffifin", "Al-Inshiqaq", "Al-Buruj", "At-Tariq",
  "Al-A'la", "Al-Ghashiyah", "Al-Fajr", "Al-Balad", "Ash-Shams",
  "Al-Layl", "Ad-Duhaa", "Ash-Sharh", "At-Tin", "Al-'Alaq",
  "Al-Qadr", "Al-Bayyinah", "Az-Zalzalah", "Al-'Adiyat", "Al-Qari'ah",
  "At-Takathur", "Al-'Asr", "Al-Humazah", "Al-Fil", "Quraysh",
  "Al-Ma'un", "Al-Kawthar", "Al-Kafirun", "An-Nasr", "Al-Masad",
  "Al-Ikhlas", "Al-Falaq", "An-Nas",
];

function detectLanguage() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "ar" || stored === "en") return stored;
  } catch {
    /* storage may be unavailable */
  }
  const browser = (
    (typeof navigator !== "undefined" && navigator.language) ||
    ""
  ).toLowerCase();
  return browser.startsWith("ar") ? "ar" : "en";
}

let currentLang = detectLanguage();

function applyLanguageAttributes() {
  if (typeof document === "undefined") return;
  document.documentElement.lang = currentLang;
  document.documentElement.dir = currentLang === "ar" ? "rtl" : "ltr";
  document.documentElement.classList.toggle("lang-en", currentLang === "en");
}

export function getLang() {
  return currentLang;
}

export function setLang(lang, { persist = true } = {}) {
  if (lang !== "ar" && lang !== "en") return currentLang;
  currentLang = lang;
  if (persist) {
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch {
      /* storage may be unavailable */
    }
  }
  applyLanguageAttributes();
  applyTranslations();
  return currentLang;
}

export function initI18n() {
  applyLanguageAttributes();
  applyTranslations();
  return currentLang;
}

export function t(key, params = {}) {
  const table = STRINGS[currentLang] || STRINGS.ar;
  let value = table[key] ?? STRINGS.ar[key] ?? key;
  value = String(value).replace(/\{(\w+)\}/g, (_, name) =>
    params[name] === undefined ? `{${name}}` : String(params[name])
  );
  return value;
}

export function applyTranslations(root = typeof document !== "undefined" ? document : null) {
  if (!root) return;
  root.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  root.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    el.setAttribute("aria-label", t(el.dataset.i18nAria));
  });
  root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder));
  });
  if (typeof document !== "undefined") document.title = t("app.title");
}

export function suraNameEn(suraIndex) {
  return SURA_NAMES_EN[suraIndex - 1] || `Surah ${suraIndex}`;
}
