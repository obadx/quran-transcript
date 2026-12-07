from quran_transcript import (
    Aya,
    MoshafAttributes,
    ReciterError,
    explain_error,
    quran_phonetizer,
)
from quran_transcript import (
    alphabet as alph,
)
from quran_transcript.phonetics.tajweed_rulses import ExplainedTajweedRule

SEPARATOR = "=" * 72
SUB_SEPARATOR = "-" * 72

TASHKEEL_TO_PH = {
    "fatha": alph.phonetics.fatha,
    "dama": alph.phonetics.dama,
    "kasra": alph.phonetics.kasra,
}


def print_mappings(uthmani_text: str, mappings) -> None:
    print("Uthmani -> phonetic mappings:")
    print(f"  {'idx':>3}  {'char':<6}  phonetic span")
    for uth_idx, span in enumerate(mappings.uth_to_ph):
        char = uthmani_text[uth_idx] if uth_idx < len(uthmani_text) else ""
        deleted = " (deleted)" if span.deleted else ""
        print(f"  {uth_idx:>3}  {char!r:<6}  {span.pos}{deleted}")
    print()


def format_tajweed_rule(rule: ExplainedTajweedRule) -> list[str]:
    default_name = rule.rule_type.name.replace("_", " ").title()
    name_ar = rule.name.ar or default_name
    name_en = rule.name.en or default_name
    lines = [
        f"- {name_ar} ({name_en})",
        f"  rule_type:   {rule.rule_type.name}",
        f"  correctness: {rule.correctness}",
        f"  ph_pivot:    {rule.ph_pivot}",
        f"  uth_pivot:   {rule.uth_pivot}",
    ]
    if rule.description.ar or rule.description.en:
        lines.append(f"  description: {rule.description.ar} ({rule.description.en})")
    if rule.ph_deps:
        lines.append(f"  ph_deps:     {rule.ph_deps}")
    if rule.uth_deps:
        lines.append(f"  uth_deps:    {rule.uth_deps}")
    lines.append(f"  golden_len:  {rule.golden_len}")
    if rule.tag:
        lines.append(f"  tag:         {rule.tag}")
    return lines


def format_tashkeel(tashkeel: str | None) -> str:
    if tashkeel is None:
        return "-"
    if tashkeel == "skoon":
        return "سكون (skoon)"
    ph_char = TASHKEEL_TO_PH.get(tashkeel)
    if ph_char is None:
        return tashkeel
    name = alph.ph_to_name[ph_char]
    return f"{name.ar} ({name.en})"


def format_ph_with_names(ph_text: str) -> str:
    names = []
    for char in ph_text:
        name = alph.ph_to_name.get(char)
        if name is not None:
            names.append(f"{name.ar} ({name.en})")
    if not names:
        return repr(ph_text)
    return f"{ph_text!r}  → {' + '.join(names)}"


def print_tajweed_rules(
    label: str,
    rules: list[ExplainedTajweedRule],
) -> None:
    print(f"  {label} ({len(rules)}):")
    if not rules:
        print("    (none)")
        return
    for rule in rules:
        for line in format_tajweed_rule(rule):
            print(f"    {line}")


def print_error(
    index: int,
    total: int,
    err: ReciterError,
    uthmani_text: str,
    ref_ph_text: str,
) -> None:
    uth_start, uth_end = err.uthmani_pos
    ph_start, ph_end = err.ph_pos
    uth_slice = uthmani_text[uth_start:uth_end]
    ref_slice = ref_ph_text[ph_start:ph_end]

    print(SUB_SEPARATOR)
    print(f"Error {index}/{total}: {err.error_type} / {err.speech_error_type}")
    print(f"  Uthmani:   {err.uthmani_pos}\n             '{uth_slice}'")
    print(f"  Ref PH : {err.ph_pos}\n             '{ref_slice}'")
    print(f"  Expected:  {format_ph_with_names(err.expected_ph)}")
    print(f"  Predicted: {format_ph_with_names(err.preditected_ph)}")
    print(f"  Expected PH :  '{err.expected_ph}'")
    print(f"  Predicted PH: '{err.preditected_ph}'")
    print(
        f"  Length:    expected_len={err.expected_len}, "
        f"predicted_len={err.predicted_len}"
    )
    if err.expected_tashkeel is not None or err.predicted_tashkeel is not None:
        print(
            f"  Tashkeel:  expected={format_tashkeel(err.expected_tashkeel)}, "
            f"predicted={format_tashkeel(err.predicted_tashkeel)}"
        )

    print_tajweed_rules("Reference Tajweed rules", err.ref_tajweed_rules)
    print_tajweed_rules("Inserted Tajweed rules", err.inserted_tajweed_rules)
    print_tajweed_rules("Replaced Tajweed rules", err.replaced_tajweed_rules)
    print_tajweed_rules("Missing Tajweed rules", err.missing_tajweed_rules)
    print()


if __name__ == "__main__":
    moshaf = MoshafAttributes(
        rewaya="hafs",
        madd_monfasel_len=4,
        madd_mottasel_len=4,
        madd_mottasel_waqf=4,
        madd_aared_len=4,
        # meem_mokhfah="meem",
    )

    uthmani_text = "قَالُوٓا۟"

    # normal madd len 1 error
    predicted_text = "قَاالُۥ"

    # مد طبيعي + تبديل + تشكيل (حذف الساكن)
    # predicted_text = "كالۥۥ"
    # predicted_text = "فكالۥۥ"
    # predicted_text = "فكۥۥلۥۥ"

    # uthmani_text = "ٱلْحَقُّ"
    # predicted_text = "ءَلحَقق"
    # predicted_text = "ءَلحقق"
    # predicted_text = "ءَلحُقق"

    # uthmani_text = "الٓمٓ"
    # predicted_text = "ءَلِف لَااااااممممِۦۦۦۦۦۦم"
    # predicted_text = "ءَلِف لَاااااممممِۦۦۦۦۦۦم"

    # uthmani_text = "لَكَ"
    # predicted_text = "لَكَا"

    # # إطهار بدل من الإدغام في أحكام النون الساكنة
    # uthmani_text = "مَن يَعْمَلْ"
    # predicted_text = "مَنيَعمَل"

    # # نطق النون المقلبة نونا مظهرة
    # uthmani_text = "مِنۢ بَعْدِ"
    # predicted_text = "مِنبَعدڇ"

    # # إنقاص مقدار غنة الإقلاب
    # uthmani_text = "مِنۢ بَعْدِ"
    # predicted_text = "مِ۾بَعدڇ"

    # # نطق النون المخفاة نونا مظهرة
    # uthmani_text = "مِن قَبْلِكَ"
    # predicted_text = "مِنقَبڇلِك"

    # # غنقاص مقدار الإخفاء
    # uthmani_text = "مِن قَبْلِكَ"
    # predicted_text = "مِںںقَبڇلِك"

    # # نطق  إظهار النون إخفاء
    # uthmani_text = "أَنْعَمْتَ"
    # predicted_text = "ءَںںنعَمت"
    # predicted_text = "ءَںںعَمت"

    # # نطق  إظهار النون نونا مشددة
    # uthmani_text = "أَنْعَمْتَ"
    # predicted_text = "ءَنننعَمت"

    # # نكق الميم الساكنة ميما مخفاة
    # uthmani_text = "وَهُمْ فِيهَا"
    # predicted_text = "وَهُ۾۾فِۦۦهَاا"
    # predicted_text = "وَهُںںںفِۦۦهَاا"
    # predicted_text = "وَهُمممفِۦۦهَاا"

    # # مط النون المظهرة
    # uthmani_text = "أَنْعَمْتَ"
    # predicted_text = "ءَننعَمت"

    # # نطقة الميم المخفاة ميما مدغمة
    # uthmani_text = "تَرْمِيهِم بِحِجَارَةٍ"
    # predicted_text = "تَرمِۦۦهِمممبِحِجَاارَه"
    # uthmani_text = "مِنۢ بَعْدِ"
    # predicted_text = "مِمممبَعدڇ"

    # # نطق الميم الخفاة عند من يجعها ميما ميما مخفاة
    # # set meem_mokhfah="meem" in Moshaf attributes
    # uthmani_text = "تَرْمِيهِم بِحِجَارَةٍ"
    # predicted_text = "تَرمِۦۦهِ۾۾۾بِحِجَاارَه"
    # uthmani_text = "مِنۢ بَعْدِ"
    # predicted_text = "مِ۾۾۾بَعدڇ"

    # # تكرار الحرف أكثر من اللازم
    # uthmani_text = "ٱلرَّحِيمِ"
    # predicted_text = "ءَررررَحِۦۦۦۦم"

    # # إظهار الحرف المدغم
    # uthmani_text = "ٱلرَّحِيمِ"
    # predicted_text = "ءَلرَحِۦۦۦۦم"

    # # التكرار المباغ فيه في الحرم المشدد
    # uthmani_text = "وَعَدَّدَهُۥ"
    # predicted_text = "وَعَددددَدَه"

    # # الألفات السبعة
    # uthmani_text = "لَّٰكِنَّا۠ هُوَ"
    # predicted_text = "لَااكِننننَااهُۥۥ"

    # uthmani_text = "لَّـٰكِنَّا۠ هُوَ ٱللَّهُ رَبِّى وَلَآ أُشْرِكُ بِرَبِّىٓ أَحَدًۭا"
    # predicted_text = "لَااكِننننَااهُوَللَااهُرَببِۦۦوَلَااااءُشرِكُبِرَببِۦۦءَحَدَاا"

    # uthmani_text = "ٱلْحَمْدُ لِلَّهِ رَبِّ ٱلْعَـٰلَمِينَ"
    # predicted_text = "ءَلحَمدُلُللَااهُرَببَلعَاالَمِۦۦن"

    # uthmani_text = "الٓمٓ"
    # predicted_text = "ءَلِفلَااممِۦۦۦۦم"

    # uthmani_text = "إِنَّ ٱللَّهَ بِكُلِّ شَىْءٍ عَلِيمٌۢ بَرَآءَةٌۭ مِّنَ ٱللَّهِ وَرَسُولِهِۦٓ"
    # predicted_text = "ءِننننَللَااهَبِكُللِشَيءِنعَلِۦۦمُمممبَرَااءَتُممممِنَللَااهِوَرَسُۥۥلِه"

    # # كسر التنوين لاتقاء السكانين
    # uthmani_text = "أَحَدٌ ٱللَّهُ"
    # predicted_text = "ءَحَدُنَللَااااه"

    # # مط غنة النون السكانة سكونا عارضا
    # uthmani_text = "ٱلْعَٰلَمِينَ"
    # predicted_text = "ءَلعَاالَمِۦۦۦۦننن"
    # uthmani_text = "ٱلْمُسْتَقِيمَ"
    # predicted_text = "ءَلمُستَقِۦۦۦۦممم"

    # # مد الحرف الأول من الملقتيين الساكنيني ولأول حرف مد
    # uthmani_text = "وَقَالَا ٱلْحَمْدُ"
    # predicted_text = "وَقَاالَااءَلحَمدڇ"

    # uthmani_text = "وَٱلْحَمْدُ"
    # predicted_text = "وَءَلحَمدڇ"

    # # إبدال الهمزة المبدلة حرف مد من جنس ما قبلها
    # uthmani_text = "ٱئْتُونِى"
    # predicted_text = "ءِءتُۥۥنِۦۦ"

    # # القلقة
    # uthmani_text = "وَٱلْحَمْدُ"
    # predicted_text = "وَلحَمد"

    uthmani_text = Aya(67, 16).get_by_imlaey_words(0, 8).uthmani
    predicted_text = "ءَمءَمِںںںتُممممَنفِسسَمَااءِءَييَخسِفَبِكُمُلءَرض"

    # uthmani_text = Aya(7, 37).get_by_imlaey_words(0, 15).uthmani
    # predicted_text = "فَمَنءَظلَمُمِممممَنِفتَرَااعَلَللَااهِكَذِبَنءَوكَذذَبَبِءَاايَااتِهِۦۦۦۦءُلَااءِكَيَنَاالُهُمنَصِۦۦبُهُممممِنَلكِتَاااب"

    ref_ph_out = quran_phonetizer(uthmani_text, moshaf, remove_spaces=True)
    errors = explain_error(
        uthmani_text=uthmani_text,
        ref_ph_text=ref_ph_out.phonemes,
        predicted_ph_text=predicted_text,
        mappings=ref_ph_out.mappings,
    )

    print(SEPARATOR)
    print("Recitation error analysis")
    print(SEPARATOR)
    print(f"Uthmani text:       `{uthmani_text}`")
    print(f"Predicted text:     `{predicted_text}`")
    print(f"Reference phonemes: `{ref_ph_out.phonemes}`")
    print()

    # print_mappings(uthmani_text, ref_ph_out.mappings)
    print(f"Total errors: {len(errors)}")
    for index, err in enumerate(errors, 1):
        print_error(index, len(errors), err, uthmani_text, ref_ph_out.phonemes)
