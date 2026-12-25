// Pyodide bridge for the annotation demo.
//
// The browser runs the REAL quran-transcript package. During development the
// wheel in data/ is built from the current working tree by
// tools/build_dev_wheel.py, so edits in src/ show up after rebuilding.

let pyodide = null;
let ready = false;
let manifest = null;

const PY_INIT = `
import json
from typing import get_args

from quran_transcript import Aya, MoshafAttributes, quran_phonetizer
from quran_transcript import alphabet as alph
from quran_transcript.phonetics import annotate as annotate_mod
from quran_transcript.phonetics.sifa import SifaOutput, _CHUNK_PHONMES_RE
from quran_transcript.phonetics.tajweed_rulses import TajweedRuleType, TAJ_TYPE_TO_RULE

_FALLBACK_MOSHAF = {
    "rewaya": "hafs",
    "madd_monfasel_len": 4,
    "madd_mottasel_len": 4,
    "madd_mottasel_waqf": 4,
    "madd_aared_len": 4,
}

_AYA = Aya()


def _get_aya(sura_idx, aya_idx):
    return _AYA.set_new(sura_idx=int(sura_idx), aya_idx=int(aya_idx))


def _phoneme_names(text, lang):
    if not text:
        return ""
    labels = []
    for ch in text:
        name = alph.ph_to_name.get(ch)
        if name is not None:
            labels.append(getattr(name, lang, "") or name.en or ch)
        else:
            labels.append(ch)
    grouped = []
    for label in labels:
        if grouped and grouped[-1][0] == label:
            grouped[-1][1] += 1
        else:
            grouped.append([label, 1])
    return " + ".join(
        f"{label} ×{count}" if count > 1 else label for label, count in grouped
    )


def _phoneme_entries():
    return [
        {"char": ch, "ar": name.ar, "en": name.en}
        for ch, name in alph.ph_to_name.items()
    ]


_SIFA_FIELD_META = {
    "hams_or_jahr": ("الهمس والجهر", "Hams / Jahr"),
    "shidda_or_rakhawa": ("الشدة والرخاوة", "Shidda / Rakhawa"),
    "tafkheem_or_taqeeq": ("التفخيم والترقيق", "Tafkheem / Tarqeeq"),
    "itbaq": ("الإطباق والانفتاح", "Itbaq / Infitah"),
    "safeer": ("الصفير", "Safeer"),
    "qalqla": ("القلقلة", "Qalqala"),
    "tikraar": ("التكرير", "Tikrar"),
    "tafashie": ("التفشي", "Tafashie"),
    "istitala": ("الاستطالة", "Istitala"),
    "ghonna": ("الغنة", "Ghonna"),
}

_SIFA_VALUE_META = {
    "hams_or_jahr": {
        "hams": ("همس", "Hams"),
        "jahr": ("جهر", "Jahr"),
    },
    "shidda_or_rakhawa": {
        "shadeed": ("شديد", "Shadeed"),
        "between": ("بين الشدة والرخاوة", "Between"),
        "rikhw": ("رخو", "Rikhw"),
    },
    "tafkheem_or_taqeeq": {
        "mofakham": ("مفخم", "Mofakham"),
        "moraqaq": ("مرقق", "Moraqaq"),
        "low_mofakham": ("مفخم قليلًا", "Low mofakham"),
    },
    "itbaq": {
        "monfateh": ("منفتح", "Monfateh"),
        "motbaq": ("مطبق", "Motbaq"),
    },
    "safeer": {
        "safeer": ("صفير", "Safeer"),
        "no_safeer": ("بلا صفير", "No safeer"),
    },
    "qalqla": {
        "moqalqal": ("مقلقل", "Moqalqal"),
        "not_moqalqal": ("غير مقلقل", "Not moqalqal"),
    },
    "tikraar": {
        "mokarar": ("مكرر", "Mokarar"),
        "not_mokarar": ("غير مكرر", "Not mokarar"),
    },
    "tafashie": {
        "motafashie": ("متفشي", "Motafashie"),
        "not_motafashie": ("غير متفشي", "Not motafashie"),
    },
    "istitala": {
        "mostateel": ("مستطيل", "Mostateel"),
        "not_mostateel": ("غير مستطيل", "Not mostateel"),
    },
    "ghonna": {
        "maghnoon": ("مغنون", "Maghnoon"),
        "not_maghnoon": ("غير مغنون", "Not maghnoon"),
    },
}


def _sifat_fields():
    fields = []
    for name, info in SifaOutput.model_fields.items():
        if name == "phonemes":
            continue
        ar_label, en_label = _SIFA_FIELD_META.get(name, (name, name))
        options = []
        for value in get_args(info.annotation):
            ar_val, en_val = _SIFA_VALUE_META.get(name, {}).get(
                value, (str(value), str(value))
            )
            options.append({"value": value, "ar": ar_val, "en": en_val})
        fields.append(
            {"key": name, "ar": ar_label, "en": en_label, "options": options}
        )
    return fields


def _rep_to_json(rep):
    if isinstance(rep, TajweedRuleType):
        rule = TAJ_TYPE_TO_RULE.get(rep)
        if rule is not None:
            ar = rule.name.ar or rep.name
            en = rule.name.en or rep.name
        else:
            ar = en = rep.name
        return {"kind": "rule", "value": rep.name, "ar": ar, "en": en}
    text = str(rep)
    if text == "first":
        return {
            "kind": "special",
            "value": "first",
            "ar": "الحرف الأول (من المشدد)",
            "en": "First letter (of the geminated pair)",
        }
    if text == "":
        return {
            "kind": "empty",
            "value": "",
            "ar": "حذف القاعدة بالكامل",
            "en": "Delete the rule entirely",
        }
    return {
        "kind": "phoneme",
        "value": text,
        "ar": _phoneme_names(text, "ar"),
        "en": _phoneme_names(text, "en"),
    }


def _build_annotate_options():
    table = getattr(annotate_mod, "_taj_to_possilble_mistaks", None)
    if table is None:
        table = getattr(annotate_mod, "_taj_to_possible_mistakes", [])
    grouped = {}
    for idx, item in enumerate(table):
        tp = item.tp.name if hasattr(item.tp, "name") else str(item.tp)
        grouped.setdefault(tp, []).append(
            {
                "index": idx,
                "correctness": item.correctness,
                "reps": [_rep_to_json(rep) for rep in item.reps],
            }
        )
    return grouped


_SIFA_FIELDS = _sifat_fields()
_ANNOTATE_OPTIONS = _build_annotate_options()
_PHONEME_MAP = {
    ch: {"ar": name.ar, "en": name.en} for ch, name in alph.ph_to_name.items()
}


def quran_meta_json():
    suras = []
    for sura_idx in range(1, 115):
        aya = _get_aya(sura_idx, 1).get()
        suras.append(
            {
                "index": sura_idx,
                "name_ar": aya.sura_name,
                "num_ayat": aya.num_ayat_in_sura,
            }
        )
    return json.dumps(
        {
            "suras": suras,
            "phonemes": _phoneme_entries(),
            "phoneme_map": _PHONEME_MAP,
            "sifat_fields": _SIFA_FIELDS,
            "annotate_options": _ANNOTATE_OPTIONS,
        },
        ensure_ascii=False,
    )


def quran_phonetize_json(payload_json):
    payload = json.loads(payload_json)
    sura_idx = int(payload["sura"])
    aya_idx = int(payload["aya"])

    settings = payload.get("settings") or {}
    merged = dict(_FALLBACK_MOSHAF)
    for key, value in settings.items():
        if value is not None:
            merged[key] = value
    moshaf = MoshafAttributes(**merged)

    aya_obj = _get_aya(sura_idx, aya_idx)
    aya_info = aya_obj.get()
    words = aya_info.uthmani_words
    max_word_idx = max(0, len(words) - 1)

    word_start = payload.get("word_start")
    word_end = payload.get("word_end")
    if word_start is None:
        word_start = 0
    if word_end is None:
        word_end = max_word_idx
    word_start = max(0, min(int(word_start), max_word_idx))
    word_end = max(0, min(int(word_end), max_word_idx))
    if word_start > word_end:
        word_start = word_end

    text = " ".join(words[word_start : word_end + 1])
    out = quran_phonetizer(text, moshaf, remove_spaces=False, sura_idx=sura_idx)

    # -- Tajweed rule occurrences (deduplicated by metadata object) -------------
    ph_rules = out.mappings.get_ph_to_tajweed_rules(out.phonemes)
    seen_rules = set()
    rules = []
    for rule_list in ph_rules:
        for rule, meta in rule_list:
            key = id(meta)
            if key in seen_rules:
                continue
            seen_rules.add(key)
            spans = [
                [int(start), int(end)]
                for start, end in [meta.uth_pivot, *meta.uth_deps]
                if start >= 0 and end >= 0
            ]
            nonempty_spans = [span for span in spans if span[1] > span[0]]
            golden = meta.golden_len
            if isinstance(golden, float) and golden.is_integer():
                golden = int(golden)
            rules.append(
                {
                    "rule_type": meta.rule_type.name,
                    "name_ar": rule.name.ar or meta.rule_type.name,
                    "name_en": rule.name.en or meta.rule_type.name,
                    "description_ar": rule.description.ar or "",
                    "description_en": rule.description.en or "",
                    "correctness": rule.correctness,
                    "tag": meta.tag or "",
                    "uth_pivot": [int(meta.uth_pivot[0]), int(meta.uth_pivot[1])],
                    "uth_deps": [
                        [int(start), int(end)] for start, end in meta.uth_deps
                    ],
                    "spans": nonempty_spans,
                    "all_spans": spans,
                    "golden_len": golden,
                }
            )

    # -- Sifat groups mapped to Uthmani spans ----------------------------------
    ph_to_uth = out.mappings.ph_to_uth
    sifat_groups = []
    for idx, match in enumerate(_CHUNK_PHONMES_RE.finditer(out.phonemes)):
        start_ph, end_ph = match.span()
        sifa = out.sifat[idx] if idx < len(out.sifat) else None
        sifa_dict = sifa.model_dump(exclude={"phonemes"}) if sifa is not None else {}
        start_uth = 0
        end_uth = 0
        if start_ph < len(ph_to_uth) and end_ph > 0 and end_ph - 1 < len(ph_to_uth):
            start_uth = int(ph_to_uth[start_ph])
            end_uth = int(ph_to_uth[end_ph - 1]) + 1
        sifat_groups.append(
            {
                "index": idx,
                "phonemes": match.group(),
                "start_ph": start_ph,
                "end_ph": end_ph,
                "start_uth": start_uth,
                "end_uth": end_uth,
                "sifa": sifa_dict,
            }
        )

    return json.dumps(
        {
            "sura_idx": sura_idx,
            "aya_idx": aya_idx,
            "sura_name": aya_info.sura_name,
            "num_ayat_in_sura": aya_info.num_ayat_in_sura,
            "uthmani_full": aya_info.uthmani,
            "uthmani_words": words,
            "selected_word_start": word_start,
            "selected_word_end": word_end,
            "uthmani_text": text,
            "phonemes": out.phonemes,
            "sifat_groups": sifat_groups,
            "rules": rules,
        },
        ensure_ascii=False,
    )
`;

export async function initQuran(update = () => {}) {
  if (ready) return manifest;

  update("manifest");
  const manifestResp = await fetch("data/manifest.json", { cache: "no-store" });
  if (!manifestResp.ok) {
    throw new Error(`Could not load data/manifest.json (HTTP ${manifestResp.status})`);
  }
  manifest = await manifestResp.json();

  update("pyodide");
  pyodide = await loadPyodide({
    indexURL: "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/",
  });

  update("numpy");
  await pyodide.loadPackage("numpy");
  update("micropip");
  await pyodide.loadPackage("micropip");
  update("pydantic");
  await pyodide.loadPackage("pydantic");

  const micropip = pyodide.pyimport("micropip");

  update("deps");
  await micropip.install(manifest.deps.map((name) => `data/${name}`));

  update("wheel");
  // deps=False: numpy/pydantic are loaded above, the other deps are installed
  // above, and the C Levenshtein dependency is replaced by the pure-Python
  // shim below (no Pyodide build exists for the C extension).
  await micropip.install(`data/${manifest.wheel}`, { deps: false });

  update("shim");
  const shimResp = await fetch(
    `data/${manifest.levenshtein}?v=${encodeURIComponent(manifest.build || "dev")}`
  );
  if (!shimResp.ok) {
    throw new Error(`Could not load data/${manifest.levenshtein}`);
  }
  const sitePackages = pyodide.runPython(
    "import sysconfig; sysconfig.get_paths()['purelib']"
  );
  pyodide.FS.writeFile(
    `${sitePackages}/Levenshtein.py`,
    await shimResp.text(),
    { encoding: "utf8" }
  );

  update("python");
  pyodide.runPython(PY_INIT);
  ready = true;
  update("ready");
  return manifest;
}

function ensureReady() {
  if (!ready || !pyodide) {
    throw new Error("quran-transcript is not ready yet");
  }
}

export function quranVersion() {
  return manifest ? manifest.version : "";
}

export function quranMeta() {
  ensureReady();
  return JSON.parse(pyodide.runPython("quran_meta_json()"));
}

export function quranPhonetize(payload) {
  ensureReady();
  pyodide.globals.set("_ann_payload", JSON.stringify(payload));
  const raw = pyodide.runPython("quran_phonetize_json(_ann_payload)");
  return JSON.parse(raw);
}
