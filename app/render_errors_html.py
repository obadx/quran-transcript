"""Render a self-contained HTML report of recitation errors.

Every example in ``tests/test_explain_error_api.py`` is run through
``quran_phonetizer`` + ``explain_error`` and rendered as a single HTML page:

* the Uthmani text in the ``me_quran`` font, with every error span in red;
* the predicted phonetic script below it (a muted developer strip);
* human-readable error cards without raw phonetic symbols;
* clickable reference Tajweed rules that highlight their combined Uthmani
  span (pivot + dependencies) in light blue;
* an AR/EN switch in the page header.

Usage::

    uv run app/render_errors_html.py
    uv run app/render_errors_html.py --out /tmp/errors.html

The output is one self-contained file: the font is embedded, so it can be
opened anywhere or shared as-is.
"""

from __future__ import annotations

import argparse
import ast
import base64
import html
import json
import re
from pathlib import Path
from string import Template

from quran_transcript import (
    MoshafAttributes,
    ReciterError,
    explain_error,
    quran_phonetizer,
)
from quran_transcript import alphabet as alph
from quran_transcript.phonetics.tajweed_rulses import ExplainedTajweedRule

APP_DIR = Path(__file__).resolve().parent
REPO_DIR = APP_DIR.parent
DEFAULT_API_FILE = REPO_DIR / "tests" / "test_explain_error_api.py"
DEFAULT_OUT = APP_DIR / "reports" / "errors_report.html"
FONT_PATH = APP_DIR / "fonts" / "me_quran_Regular.ttf"

_ASSIGN_RE = re.compile(r"^(#\s*)?(uthmani_text|predicted_text)\s*=\s*(.+?)\s*$")

TYPE_LABELS = {
    "normal": ("عادي", "Normal"),
    "tajweed": ("تجويد", "Tajweed"),
    "tashkeel": ("حركات", "Tashkeel"),
}
OP_LABELS = {
    "insert": ("إضافة", "Added"),
    "delete": ("حذف", "Deleted"),
    "replace": ("استبدال", "Replaced"),
}
TASHKEEL_LABELS = {
    "fatha": ("فتحة", "Fatha"),
    "dama": ("ضمة", "Damma"),
    "kasra": ("كسرة", "Kasra"),
    "skoon": ("سكون", "Sukoon"),
}


# ---------------------------------------------------------------------------
# Extract the examples from the api script (active and commented assignments).


def extract_cases(api_file: Path) -> list[dict]:
    cases: list[dict] = []
    current_uthmani: str | None = None
    block_label = ""
    pending_label: str | None = None
    meem_mode = False

    for raw_line in api_file.read_text().splitlines():
        line = raw_line.strip()
        assignment = _ASSIGN_RE.match(line)
        if assignment:
            try:
                value = ast.literal_eval(assignment.group(3))
            except (SyntaxError, ValueError):
                continue
            if assignment.group(2) == "uthmani_text":
                current_uthmani = value
                block_label = pending_label or ""
                pending_label = None
            elif current_uthmani is not None:
                cases.append(
                    {
                        "label": pending_label or block_label,
                        "uthmani": current_uthmani,
                        "predicted": value,
                        "meem_mokhfah": meem_mode,
                    }
                )
                # A label between aya variants belongs to the next variant only.
                pending_label = None
            continue

        if line.startswith("#"):
            text = line.lstrip("# ").strip()
            if not text:
                continue
            if "meem_mokhfah" in text:
                # The api script says to enable this moshaf option for the
                # examples that follow this comment.
                meem_mode = True
                continue
            pending_label = text
            meem_mode = False

    return cases


# ---------------------------------------------------------------------------
# Human-readable names (MultiLangText based).


def bi(ar: str, en: str, extra_class: str = "") -> str:
    """Both languages in the DOM; CSS shows the one matching ``html[lang]``."""
    class_attr = f" bi {extra_class}" if extra_class else " bi"
    return (
        f'<span class="{class_attr.strip()}">'
        f'<span class="ar">{html.escape(ar)}</span>'
        f'<span class="en">{html.escape(en)}</span>'
        f"</span>"
    )


def phoneme_name(char: str, lang: str) -> str:
    name = alph.ph_to_name.get(char)
    if name is None:
        return char
    return getattr(name, lang, "") or char


def phoneme_names(text: str, lang: str) -> str:
    """Join phoneme names, collapsing consecutive repeats (``مد ألف ×٢``)."""
    if not text:
        return ""
    parts: list[list] = []
    for char in text:
        label = phoneme_name(char, lang)
        if parts and parts[-1][0] == label:
            parts[-1][1] += 1
        else:
            parts.append([label, 1])
    return " + ".join(
        f"{label} ×{count}" if count > 1 else label for label, count in parts
    )


def rule_name(rule: ExplainedTajweedRule, lang: str) -> str:
    name = getattr(rule.name, lang, "") or ""
    if name:
        return name
    fallback = rule.rule_type.name.replace("_", " ").title()
    return fallback


def format_number(value) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


# ---------------------------------------------------------------------------
# HTML fragments.


def rule_chip(rule: ExplainedTajweedRule) -> str:
    ar = rule_name(rule, "ar")
    en = rule_name(rule, "en")
    # Highlight the pivot and every dependency as one continuous span.
    spans = [rule.uth_pivot, *rule.uth_deps]
    valid = [span for span in spans if span[0] >= 0 and span[1] >= 0]
    if valid:
        start = min(span[0] for span in valid)
        end = max(span[1] for span in valid)
        return (
            f'<button type="button" class="chip chip-click" '
            f'data-start="{start}" data-end="{end}">{bi(ar, en)}</button>'
        )
    return f'<span class="chip">{bi(ar, en)}</span>'


def render_rules_sections(err: ReciterError) -> list[str]:
    sections: list[str] = []
    if err.ref_tajweed_rules:
        chips = "".join(rule_chip(rule) for rule in err.ref_tajweed_rules)
        sections.append(
            f'<div class="line">{bi("القواعد المرجعية", "Reference rules")}: '
            f"{chips}</div>"
        )
    if err.inserted_tajweed_rules:
        chips = "".join(rule_chip(rule) for rule in err.inserted_tajweed_rules)
        sections.append(f'<div class="line">{bi("أُضيفت", "Added")}: {chips}</div>')
    if err.replaced_tajweed_rules:
        chips = "".join(rule_chip(rule) for rule in err.replaced_tajweed_rules)
        sections.append(f'<div class="line">{bi("استُبدلت", "Replaced")}: {chips}</div>')
    if err.missing_tajweed_rules:
        chips = "".join(rule_chip(rule) for rule in err.missing_tajweed_rules)
        sections.append(f'<div class="line">{bi("فُقدت", "Missing")}: {chips}</div>')
    return sections


def render_error(err: ReciterError, uthmani_text: str, index: int) -> str:
    type_ar, type_en = TYPE_LABELS[err.error_type]
    op_ar, op_en = OP_LABELS[err.speech_error_type]

    start, end = err.uthmani_pos
    snippet = uthmani_text[start:end]
    if snippet:
        snippet_html = f'<span class="uth-snippet">{html.escape(snippet)}</span>'
    else:
        snippet_html = bi("—", "—")

    lines: list[str] = []

    if err.error_type == "normal":
        expected_ar = phoneme_names(err.expected_ph, "ar")
        expected_en = phoneme_names(err.expected_ph, "en")
        predicted_ar = phoneme_names(err.preditected_ph, "ar")
        predicted_en = phoneme_names(err.preditected_ph, "en")
        if err.speech_error_type == "replace":
            lines.append(
                f'<div class="line">{bi("المتوقع", "Expected")}: '
                f"{bi(expected_ar, expected_en)} — "
                f"{bi('المسموع', 'Heard')}: {bi(predicted_ar, predicted_en)}</div>"
            )
        elif err.speech_error_type == "insert":
            lines.append(
                f'<div class="line">{bi("أُضيف", "Added")}: '
                f"{bi(predicted_ar, predicted_en)}</div>"
            )
        else:
            lines.append(
                f'<div class="line">{bi("حُذف", "Deleted")}: '
                f"{bi(expected_ar, expected_en)}</div>"
            )
    else:
        if err.error_type == "tashkeel":
            golden = TASHKEEL_LABELS.get(err.expected_tashkeel or "")
            heard = TASHKEEL_LABELS.get(err.predicted_tashkeel or "")
            parts: list[str] = []
            if golden:
                parts.append(f"{bi('الحركة الصحيحة', 'Correct haraka')}: {bi(*golden)}")
            if heard:
                parts.append(f"{bi('المسموعة', 'Heard')}: {bi(*heard)}")
            if parts:
                lines.append('<div class="line">' + " — ".join(parts) + "</div>")

        lines.extend(render_rules_sections(err))

    if err.expected_len != -1:
        lines.append(
            f'<div class="line count">{bi("تغيّر العدد", "Count altered")}: '
            f"{bi('المتوقع', 'Expected')} {format_number(err.expected_len)} — "
            f"{bi('المسموع', 'Heard')} {format_number(err.predicted_len)}</div>"
        )

    return (
        f'<div class="err-card type-{err.error_type}">'
        f'<div class="err-head">'
        f'<span class="err-num">{index}</span>'
        f'<span class="badge badge-type">{bi(type_ar, type_en)}</span>'
        f'<span class="badge badge-op">{bi(op_ar, op_en)}</span>'
        f"</div>"
        f'<div class="line loc">{bi("الموضع", "Location")}: {snippet_html}</div>'
        + "".join(lines)
        + "</div>"
    )


def render_case(index: int, case: dict, errors: list[ReciterError]) -> str:
    ranges = [
        [err.uthmani_pos[0], err.uthmani_pos[1]]
        for err in errors
        if err.uthmani_pos[1] > err.uthmani_pos[0]
    ]
    ranges_json = html.escape(json.dumps(ranges), quote=True)

    label = case["label"]
    label_html = (
        f'<span class="case-label">{bi(label, label, "case-label-bi")}</span>'
        if label
        else ""
    )

    if errors:
        errors_html = "".join(
            render_error(err, case["uthmani"], number)
            for number, err in enumerate(errors, 1)
        )
    else:
        errors_html = (
            f'<div class="no-errors">{bi("لا توجد أخطاء", "No errors detected")}</div>'
        )

    return (
        f'<section class="case-card">'
        f'<div class="case-head">'
        f'<span class="case-num">{bi(f"مثال {index}", f"Example {index}")}</span>'
        f"{label_html}</div>"
        f'<div class="aya" dir="rtl" data-errors="{ranges_json}">'
        f"{html.escape(case['uthmani'])}</div>"
        f'<div class="pred"><span class="pred-label">'
        f"{bi('الرسم الصوتي المتوقع', 'Predicted phonetic script')}</span>"
        f'<code dir="rtl">{html.escape(case["predicted"])}</code></div>'
        f'<div class="errors">{errors_html}</div>'
        f"</section>"
    )


# ---------------------------------------------------------------------------
# Page template.


PAGE_TEMPLATE = Template(
    """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>تقرير أخطاء التلاوة — Recitation Error Report</title>
<style>
@font-face {
  font-family: "MeQuran";
  src: url(data:font/ttf;base64,$font_b64) format("truetype");
}
:root {
  --bg: #faf9f6;
  --card: #ffffff;
  --ink: #1f2937;
  --muted: #6b7280;
  --line: #e5e7eb;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Tahoma, sans-serif;
}
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  padding: 1rem 1.5rem;
  background: var(--card);
  border-bottom: 1px solid var(--line);
  position: sticky;
  top: 0;
  z-index: 10;
}
header h1 { font-size: 1.15rem; margin: 0; }
.controls { display: flex; align-items: center; gap: 1rem; }
.legend { display: flex; align-items: center; gap: .4rem; color: var(--muted); font-size: .8rem; }
.legend .swatch { width: .9rem; height: .9rem; border-radius: .2rem; display: inline-block; }
.legend .swatch.red { background: rgba(220, 38, 38, .32); }
.legend .swatch.blue { background: rgba(59, 130, 246, .4); }
#lang-toggle {
  border: 1px solid var(--line);
  background: #fff;
  border-radius: 999px;
  padding: .35rem .9rem;
  font-size: .85rem;
  cursor: pointer;
}
#lang-toggle:hover { border-color: #f59e0b; }
.warning {
  margin: 1rem 1.5rem 0;
  padding: .6rem 1rem;
  border-radius: .5rem;
  background: #fef3c7;
  color: #92400e;
  font-size: .85rem;
}
main { max-width: 980px; margin: 0 auto; padding: 1.25rem; }
.case-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: .9rem;
  padding: 1.1rem 1.25rem;
  margin-bottom: 1.25rem;
}
.case-head { display: flex; align-items: baseline; gap: .75rem; flex-wrap: wrap; margin-bottom: .35rem; }
.case-num { font-weight: 700; font-size: .95rem; }
.case-label { color: var(--muted); font-size: .85rem; }
.aya {
  font-family: "MeQuran", serif;
  font-size: 2.05rem;
  line-height: 2.1;
  padding: .5rem .15rem;
  word-break: break-word;
}
.pred {
  color: var(--muted);
  font-size: .82rem;
  display: flex;
  align-items: baseline;
  gap: .5rem;
  flex-wrap: wrap;
  margin-bottom: .9rem;
}
.pred code {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  background: #f3f4f6;
  border-radius: .35rem;
  padding: .15rem .45rem;
  direction: rtl;
}
.err-card {
  border: 1px solid var(--line);
  border-inline-start: 4px solid var(--line);
  border-radius: .6rem;
  padding: .6rem .8rem;
  margin-top: .6rem;
  background: #fff;
}
.err-card.type-normal { border-inline-start-color: #6366f1; }
.err-card.type-tajweed { border-inline-start-color: #16a34a; }
.err-card.type-tashkeel { border-inline-start-color: #9333ea; }
.err-head { display: flex; align-items: center; gap: .45rem; margin-bottom: .35rem; }
.err-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.35rem;
  height: 1.35rem;
  border-radius: 999px;
  background: #f3f4f6;
  font-size: .78rem;
  font-weight: 700;
}
.badge { border-radius: 999px; padding: .1rem .55rem; font-size: .72rem; font-weight: 600; }
.badge-type { background: #f3f4f6; color: #374151; }
.type-normal .badge-type { background: #e0e7ff; color: #3730a3; }
.type-tajweed .badge-type { background: #dcfce7; color: #166534; }
.type-tashkeel .badge-type { background: #f3e8ff; color: #6b21a8; }
.badge-op { background: #fff7ed; color: #9a3412; }
.line { font-size: .88rem; margin: .22rem 0; display: flex; align-items: baseline; gap: .35rem; flex-wrap: wrap; }
.line.loc { color: var(--muted); }
.line.count { color: #9a3412; font-weight: 600; }
.uth-snippet { font-family: "MeQuran", serif; font-size: 1.15rem; }
.chip {
  display: inline-block;
  border: 1px solid var(--line);
  background: #f9fafb;
  border-radius: 999px;
  padding: .1rem .55rem;
  font: inherit;
  font-size: .78rem;
  color: var(--ink);
}
button.chip { cursor: pointer; }
button.chip:hover { border-color: #3b82f6; }
button.chip.active { background: #dbeafe; border-color: #3b82f6; }
.no-errors {
  margin-top: .6rem;
  padding: .5rem .8rem;
  border-radius: .5rem;
  background: #ecfdf5;
  color: #047857;
  font-size: .85rem;
}
::highlight(rt-error) {
  background-color: rgba(220, 38, 38, .32);
  color: #7f1d1d;
}
::highlight(rt-rule) {
  background-color: rgba(59, 130, 246, .32);
  color: #1e3a8a;
}
html[lang="ar"] .en { display: none; }
html[lang="en"] .ar { display: none; }
</style>
</head>
<body>
<header>
  <h1>$title</h1>
  <div class="controls">
    <span class="legend">
      <span class="swatch red"></span>$legend_error
      <span class="swatch blue"></span>$legend_rule
    </span>
    <button id="lang-toggle" type="button">English</button>
  </div>
</header>
<div id="hl-warning" class="warning" hidden>
  هذا المتصفح لا يدعم CSS Custom Highlight API، لذا لن تظهر التمييزات.
  (This browser does not support the CSS Custom Highlight API, so highlights
  will not show.)
</div>
<main>
$cases
</main>
<script>
(function () {
  function makeRange(root, start, end) {
    var node = root.firstChild;
    if (!node) { return null; }
    var length = node.length;
    var s = Math.max(0, Math.min(start, length));
    var e = Math.max(0, Math.min(end, length));
    if (s === e && s < length) { e = s + 1; }
    if (s === e) { return null; }
    var range = document.createRange();
    range.setStart(node, s);
    range.setEnd(node, e);
    return range;
  }

  var supportsHighlights = !!(window.CSS && CSS.highlights && window.Highlight);
  if (!supportsHighlights) {
    document.getElementById("hl-warning").hidden = false;
  } else {
    var errorHighlight = new Highlight();
    document.querySelectorAll(".aya").forEach(function (aya) {
      var ranges = JSON.parse(aya.dataset.errors || "[]");
      ranges.forEach(function (pair) {
        var range = makeRange(aya, pair[0], pair[1]);
        if (range) { errorHighlight.add(range); }
      });
    });
    CSS.highlights.set("rt-error", errorHighlight);

    var selectedChip = null;
    document.querySelectorAll(".chip-click").forEach(function (chip) {
      chip.addEventListener("click", function () {
        if (selectedChip === chip) {
          // Clicking the active rule again clears the highlight.
          CSS.highlights.delete("rt-rule");
          chip.classList.remove("active");
          selectedChip = null;
          return;
        }

        var card = chip.closest(".case-card");
        var aya = card.querySelector(".aya");
        var range = makeRange(
          aya, Number(chip.dataset.start), Number(chip.dataset.end)
        );
        var ruleHighlight = new Highlight();
        if (range) { ruleHighlight.add(range); }
        CSS.highlights.set("rt-rule", ruleHighlight);

        if (selectedChip) { selectedChip.classList.remove("active"); }
        chip.classList.add("active");
        selectedChip = chip;
      });
    });
  }

  var toggle = document.getElementById("lang-toggle");
  toggle.addEventListener("click", function () {
    var root = document.documentElement;
    var toEnglish = root.lang === "ar";
    root.lang = toEnglish ? "en" : "ar";
    root.dir = toEnglish ? "ltr" : "rtl";
    toggle.textContent = toEnglish ? "العربية" : "English";
  });
})();
</script>
</body>
</html>
"""
)


# ---------------------------------------------------------------------------


def build_case_errors(case: dict, moshaf: MoshafAttributes) -> list[ReciterError]:
    ref_out = quran_phonetizer(case["uthmani"], moshaf, remove_spaces=True)
    return explain_error(
        uthmani_text=case["uthmani"],
        ref_ph_text=ref_out.phonemes,
        predicted_ph_text=case["predicted"],
        mappings=ref_out.mappings,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-file",
        type=Path,
        default=DEFAULT_API_FILE,
        help="Script whose examples are rendered (default: %(default)s)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help="Output HTML path (default: %(default)s)",
    )
    args = parser.parse_args()

    cases = extract_cases(args.api_file)
    if not cases:
        raise SystemExit(f"No examples found in {args.api_file}")

    moshaf = MoshafAttributes(
        rewaya="hafs",
        madd_monfasel_len=4,
        madd_mottasel_len=4,
        madd_mottasel_waqf=4,
        madd_aared_len=4,
    )
    moshaf_meem = MoshafAttributes(
        rewaya="hafs",
        madd_monfasel_len=4,
        madd_mottasel_len=4,
        madd_mottasel_waqf=4,
        madd_aared_len=4,
        meem_mokhfah="meem",
    )

    rendered_cases: list[str] = []
    total_errors = 0
    for index, case in enumerate(cases, 1):
        moshaf_ = moshaf_meem if case["meem_mokhfah"] else moshaf
        errors = build_case_errors(case, moshaf_)
        total_errors += len(errors)
        rendered_cases.append(render_case(index, case, errors))
        print(f"[{index:2d}/{len(cases)}] {len(errors):2d} errors")

    font_b64 = base64.b64encode(FONT_PATH.read_bytes()).decode("ascii")
    page = PAGE_TEMPLATE.substitute(
        font_b64=font_b64,
        title=bi("تقرير أخطاء التلاوة", "Recitation Error Report"),
        legend_error=bi("موضع الخطأ", "Error location"),
        legend_rule=bi("موضع القاعدة", "Rule location"),
        cases="\n".join(rendered_cases),
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page)
    print(f"\n{len(cases)} examples, {total_errors} errors\nwritten to: {args.out}")


if __name__ == "__main__":
    main()
