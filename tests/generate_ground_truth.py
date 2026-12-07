"""Regenerate the ground-truth rows in tests/test_explain_error_pytest.py.

Every example from tests/test_explain_error_api.py is run through
``quran_phonetizer`` + ``explain_error`` and the actual output is written
verbatim into the ``API_GROUND_TRUTH`` block of the test file. The expected
values are never hand-written; they are the frozen behavior of the code.

Usage::

    uv run tests/generate_ground_truth.py

Then review the diff of ``tests/test_explain_error_pytest.py``.
"""

from __future__ import annotations

import pathlib
import sys

TESTS_DIR = pathlib.Path(__file__).parent
sys.path.insert(0, str(TESTS_DIR))

from quran_transcript import (
    Aya,
    MoshafAttributes,
    explain_error,
    quran_phonetizer,
)
from test_explain_error_pytest import _error_signature

TEST_FILE = TESTS_DIR / "test_explain_error_pytest.py"
BEGIN = "    # GROUND TRUTH BEGIN (generated -- do not edit)"
END = "    # GROUND TRUTH END"

# Same recitation options as the `moshaf` fixtures in the test file.
MOSHAF = MoshafAttributes(
    rewaya="hafs",
    madd_monfasel_len=4,
    madd_mottasel_len=4,
    madd_mottasel_waqf=4,
    madd_aared_len=4,
)
MOSHAF_MEEM = MoshafAttributes(
    rewaya="hafs",
    madd_monfasel_len=4,
    madd_mottasel_len=4,
    madd_mottasel_waqf=4,
    madd_aared_len=4,
    meem_mokhfah="meem",
)

# (id, comment, meem_mokhfah, uthmani_text, predicted_text)
# The cases mirror tests/test_explain_error_api.py one comment at a time,
# including the variants that the api script overwrote before running.
CASES = [
    (
        "normal-madd-len-1",
        "# normal madd len 1 error",
        False,
        "قَالُوٓا۟",
        "قَاالُۥ",
    ),
    (
        "madd-tabdeel-tashkeel",
        "# مد طبيعي + تبديل + تشكيل (حذف الساكن)",
        False,
        "قَالُوٓا۟",
        "كالۥۥ",
    ),
    (
        "madd-tabdeel-tashkeel-fa",
        "# متغير مع إضافة فاء",
        False,
        "قَالُوٓا۟",
        "فكالۥۥ",
    ),
    (
        "madd-tabdeel-tashkeel-split",
        "# متغير مع إضافة فاء وتقطيع",
        False,
        "قَالُوٓا۟",
        "فكۥۥلۥۥ",
    ),
    (
        "haqq-1",
        "# ٱلْحَقُّ",
        False,
        "ٱلْحَقُّ",
        "ءَلحَقق",
    ),
    (
        "haqq-2",
        "# ٱلْحَقُّ متغير",
        False,
        "ٱلْحَقُّ",
        "ءَلحقق",
    ),
    (
        "haqq-3",
        "# ٱلْحَقُّ متغير بالضمة",
        False,
        "ٱلْحَقُّ",
        "ءَلحُقق",
    ),
    (
        "alem-long",
        "# الٓمٓ",
        False,
        "الٓمٓ",
        "ءَلِف لَااااااممممِۦۦۦۦۦۦم",
    ),
    (
        "alem-short",
        "# الٓمٓ متغير",
        False,
        "الٓمٓ",
        "ءَلِف لَاااااممممِۦۦۦۦۦۦم",
    ),
    (
        "laka-madd",
        "# لَكَ",
        False,
        "لَكَ",
        "لَكَا",
    ),
    (
        "idgham-izhar-noon",
        "# إظهار بدل من الإدغام في أحكام النون الساكنة",
        False,
        "مَن يَعْمَلْ",
        "مَنيَعمَل",
    ),
    (
        "iqlab-noon-izhar",
        "# نطق النون المقلبة نونا مظهرة",
        False,
        "مِنۢ بَعْدِ",
        "مِنبَعدڇ",
    ),
    (
        "iqlab-ghunnah-short",
        "# إنقاص مقدار غنة الإقلاب",
        False,
        "مِنۢ بَعْدِ",
        "مِ۾بَعدڇ",
    ),
    (
        "ikhfa-noon-izhar",
        "# نطق النون المخفاة نونا مظهرة",
        False,
        "مِن قَبْلِكَ",
        "مِنقَبڇلِك",
    ),
    (
        "ikhfa-ghunnah-short",
        "# إنقاص مقدار الإخفاء",
        False,
        "مِن قَبْلِكَ",
        "مِںںقَبڇلِك",
    ),
    (
        "izhar-instead-of-ikhfa-noon",
        "# نطق إظهار النون إخفاء",
        False,
        "أَنْعَمْتَ",
        "ءَںںنعَمت",
    ),
    (
        "izhar-instead-of-ikhfa",
        "# نطق إظهار النون إخفاء متغير",
        False,
        "أَنْعَمْتَ",
        "ءَںںعَمت",
    ),
    (
        "noon-madd",
        "# مد النون المظهرة",
        False,
        "أَنْعَمْتَ",
        "ءَننعَمت",
    ),
    (
        "meem-ikhfa-as-idgham",
        "# نطق الميم المخفاة ميما مدغمة",
        False,
        "تَرْمِيهِم بِحِجَارَةٍ",
        "تَرمِۦۦهِمممبِحِجَاارَه",
    ),
    (
        "meem-idgham-as-noon",
        "# نطق الميم المدغمة نونا",
        False,
        "مِنۢ بَعْدِ",
        "مِمممبَعدڇ",
    ),
    (
        "meem-mokhfah-as-meem",
        "# نطق الميم المخفاة ميما مخفاة (meem_mokhfah='meem')",
        True,
        "تَرْمِيهِم بِحِجَارَةٍ",
        "تَرمِۦۦهِ۾۾۾بِحِجَاارَه",
    ),
    (
        "meem-mokhfah-iqlab",
        "# الإقلاب مع meem_mokhfah='meem'",
        True,
        "مِنۢ بَعْدِ",
        "مِ۾۾۾بَعدڇ",
    ),
    (
        "harf-repeat",
        "# تكرار الحرف أكثر من اللازم",
        False,
        "ٱلرَّحِيمِ",
        "ءَررررَحِۦۦۦۦم",
    ),
    (
        "idgham-izhar-raa",
        "# إظهار الحرف المدغم",
        False,
        "ٱلرَّحِيمِ",
        "ءَلرَحِۦۦۦۦم",
    ),
    (
        "shadda-repeat",
        "# التكرار المبالغ فيه في الحرف المشدد",
        False,
        "وَعَدَّدَهُۥ",
        "وَعَددددَدَه",
    ),
    (
        "sabaa-alifat",
        "# الألفات السبعة",
        False,
        "لَّٰكِنَّا۠ هُوَ",
        "لَااكِننننَااهُۥۥ",
    ),
    (
        "tanween-kasr",
        "# كسر التنوين",
        False,
        "أَحَدٌ ٱللَّهُ",
        "ءَحَدُنُللَااااه",
    ),
    (
        "iltiqaa-sakenayn",
        "# حذف الحرف الأول من الملتقيان الساكنان",
        False,
        "وَقَالَا ٱلْحَمْدُ",
        "وَقَاالَااءَلحَمدڇ",
    ),
    (
        "aya-7-37-last-api-case",
        "# آخر مثال في tests/test_explain_error_api.py",
        False,
        Aya(7, 37).get_by_imlaey_words(0, 15).uthmani,
        "فَمَنءَظلَمُمِممممَنِفتَرَااعَلَللَااهِكَذِبَنءَوكَذذَبَبِ"
        "ءَاايَااتِهِۦۦۦۦءُلَااءِكَيَنَاالُهُمنَصِۦۦبُهُممممِنَلكِتَاااب",
    ),
]


def _render_signatures(signatures: list[dict]) -> list[str]:
    if not signatures:
        return ["        [],"]
    lines = ["        ["]
    for sig in signatures:
        lines.append("            {")
        for key, value in sig.items():
            lines.append(f'                "{key}": {value!r},')
        lines.append("            },")
    lines.append("        ],")
    return lines


def _render_row(case: tuple) -> list[str]:
    case_id, comment, meem_mokhfah, uthmani_text, predicted_text = case
    moshaf_ = MOSHAF_MEEM if meem_mokhfah else MOSHAF

    try:
        ref_ph_out = quran_phonetizer(
            uthmani_text,
            moshaf_,
            remove_spaces=True,
        )
        errors = explain_error(
            uthmani_text=uthmani_text,
            ref_ph_text=ref_ph_out.phonemes,
            predicted_ph_text=predicted_text,
            mappings=ref_ph_out.mappings,
        )
        expected_lines = _render_signatures(
            [_error_signature(err) for err in errors]
        )
        marks_lines = []
    except Exception as exc:
        expected_lines = [
            "        [],  # unreachable: the code currently raises",
        ]
        marks_lines = [
            "        marks=pytest.mark.xfail(",
            f"            raises={type(exc).__name__},",
            f"            reason={f'the code currently raises {type(exc).__name__}'!r},",
            "        ),",
        ]

    lines = [f"    {comment}", "    pytest.param("]
    lines.append(f"        {uthmani_text!r},")
    lines.append(f"        {predicted_text!r},")
    lines.append(
        f"        {meem_mokhfah},  # meem_mokhfah"
        if meem_mokhfah
        else "        False,  # meem_mokhfah"
    )
    lines.extend(expected_lines)
    lines.extend(marks_lines)
    lines.append(f"        id={case_id!r},")
    lines.append("    ),")
    return lines


def main() -> None:
    rendered: list[str] = []
    for case in CASES:
        rendered.extend(_render_row(case))
        rendered.append("")

    content = TEST_FILE.read_text()
    begin_idx = content.index(BEGIN) + len(BEGIN)
    end_idx = content.index(END)
    new_content = (
        content[:begin_idx] + "\n" + "\n".join(rendered) + "\n" + content[end_idx:]
    )
    TEST_FILE.write_text(new_content)
    print(f"Regenerated {len(CASES)} ground-truth rows in {TEST_FILE}")


if __name__ == "__main__":
    main()
