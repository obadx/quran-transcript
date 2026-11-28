from collections.abc import Iterable

import Levenshtein as lv

from ..alphabet import phonetic_groups as phg
from ..alphabet import phonetics as ph
from .conv_base_operation import PhonetizerMappings
from .error_pat import (
    PhonemesGroupsAligment,
    ReciterError,
    ReciterErrPatern,
    TashkeelErrorType,
)
from .sifa import chunck_phonemes
from .tajweed_rulses import ExplainedTajweedRule, FullTajweedRuleType, TajweedRuleType


def to_explained_tajweed_rules(
    rules: Iterable[FullTajweedRuleType],
) -> list[ExplainedTajweedRule]:
    """Convert internal ``(rule, metadata)`` pairs to final output structs."""
    return [ExplainedTajweedRule.from_(taj, meta) for taj, meta in rules]


# TODO: Testing
def align_phonemes_groups(
    ref_ph_groups: list[str], pred_ph_groups: list[str]
) -> list[PhonemesGroupsAligment]:
    ref_text = [t[0] for t in ref_ph_groups]
    pred_text = [t[0] for t in pred_ph_groups]
    out_aligments = []

    for out in lv.opcodes(ref_text, pred_text):
        # disassemble operations so every item contains a single change for a single index
        if out[0] in {"equal", "replace"}:
            for ref_start, pred_start in zip(
                range(out[1], out[2]), range(out[3], out[4])
            ):
                out_aligments.append(
                    PhonemesGroupsAligment(
                        op_type=out[0],
                        ref_idx=ref_start,
                        pred_idx=pred_start,
                    )
                )
        elif out[0] == "insert":
            for pred_start in range(out[3], out[4]):
                out_aligments.append(
                    PhonemesGroupsAligment(
                        op_type="insert",
                        ref_idx=out[1],
                        pred_idx=pred_start,
                    )
                )
        elif out[0] == "delete":
            for ref_start in range(out[1], out[2]):
                out_aligments.append(
                    PhonemesGroupsAligment(
                        op_type="delete",
                        ref_idx=ref_start,
                        pred_idx=out[3],
                    )
                )

    return out_aligments


def get_ref_phonetic_groups_tajweed_rules(
    ref_ph_str: str,
    ref_ph_groups: list[str],
    mappings: PhonetizerMappings,
) -> list[list[FullTajweedRuleType]]:
    ref_tajweed_rules: list[list[FullTajweedRuleType]] = []
    start = 0
    end = 0
    ph_to_taj_rles = mappings.get_ph_to_tajweed_rules(ref_ph_str)
    # Computing Tajweed rules O(len(ref_ph_text))
    for ph_g in ref_ph_groups:
        end += len(ph_g)
        # Some rules (e.g. madd) span more than one phoneme, so collect all
        # rules attached to any phoneme of this group.
        group_rules: list[FullTajweedRuleType] = []
        for phoneme_rules in ph_to_taj_rles[start:end]:
            group_rules.extend(phoneme_rules)
        ref_tajweed_rules.append(group_rules)
        start = end
    ref_tajweed_rules[-1].extend(ph_to_taj_rles[end])
    return ref_tajweed_rules


HARAKA_TO_TASHKEEL_ERR: dict[str, TashkeelErrorType] = {
    ph.fatha: "fatha",
    ph.dama: "dama",
    ph.kasra: "kasra",
}


def get_tasshkeel_error(
    ref_ph: str,
    pred_ph: str,
    uthmani_pos: tuple[int, int],
    ph_pos: tuple[int, int],
    ref_tajweed_rules: list[ExplainedTajweedRule] = [],
) -> ReciterError:
    if len(pred_ph) > len(ref_ph):
        sp_tp = "insert"
    elif len(pred_ph) < len(ref_ph):
        sp_tp = "delete"
    else:
        sp_tp = "replace"

    err = ReciterError(
        uthmani_pos=uthmani_pos,
        ph_pos=ph_pos,
        error_type="tashkeel",
        speech_error_type=sp_tp,
        expected_ph=ref_ph,
        preditected_ph=pred_ph,
        expected_tashkeel=HARAKA_TO_TASHKEEL_ERR.get(ref_ph[-1], "skoon"),
        predicted_tashkeel=HARAKA_TO_TASHKEEL_ERR.get(pred_ph[-1], "skoon"),
        ref_tajweed_rules=ref_tajweed_rules,
    )
    return err


ERR_PATERNS = [
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # --- أحكام النون الساكنة والتننوين ----------
    # 1. القلب نونا مظهرة
    # نطق النون المدغمة نونا مظهرة
    ReciterErrPatern(
        f"R:<i:{ph.noon}><e,t0:[{ph.yaa}{ph.meem}{ph.waw}]>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IDGHAM_GONNAH_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IZHAR_NOON,),
    ),
    # نطق النون المقلبة نونا مظهرة
    ReciterErrPatern(
        f"R:<r,t0:{ph.noon}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IQLAB_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IZHAR_NOON,),
    ),
    # نطق النون المخفاة نونا مظهرة
    ReciterErrPatern(
        f"R:<r,t0:{ph.noon}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IKHFAA_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IZHAR_NOON,),
    ),
    # ************************
    # نطق النون المظهرة نونا مخفاة
    ReciterErrPatern(
        f"R:<i:{ph.noon_mokhfah}><e,t0:{ph.noon}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IZHAR_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IKHFAA_NOON,),
    ),
    ReciterErrPatern(
        f"R:<r,t0:{ph.noon_mokhfah}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IZHAR_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IKHFAA_NOON,),
    ),
    # ************************
    # نطق النون المظهرة نونا مدغمة
    ReciterErrPatern(
        f"R:<e,t0:{ph.noon}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IZHAR_NOON in rule_types
                and (
                    len(pred_g) > 1
                    if pred_g[-1] not in phg.harakat
                    else (len(pred_g) - 1) > 1
                )
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.MOSHADAD_NOON,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # الخلط بين الميم المخفاة والميم المدغمة
    ReciterErrPatern(
        f"R:<r,t0:{ph.meem}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IKHFAA_MEEM in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IDGHAM_MEEM,),
    ),
    ReciterErrPatern(
        f"R:<r,t0:{ph.meem}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IQLAB_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IDGHAM_GONNAH_NOON,),
    ),
    # العكس
    ReciterErrPatern(
        f"R:<r,t0:{ph.meem_mokhfah}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IKHFAA_MEEM in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
    ),
    ReciterErrPatern(
        f"R:<r,t0:{ph.meem_mokhfah}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IQLAB_NOON in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # خلط الميم المظهرة بالميم المخفاة
    ReciterErrPatern(
        f"R:<r,t0:[{ph.meem_mokhfah}{ph.noon_mokhfah}]>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IZHAR_MEEM in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IKHFAA_MEEM,),
    ),
    ReciterErrPatern(
        f"R:<e,t0:{ph.meem}>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IZHAR_MEEM in rule_types
                and (
                    len(pred_g) > 1
                    if pred_g[-1] not in phg.harakat
                    else (len(pred_g) - 1) > 1
                )
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.MOSHADAD_MEEM,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # مكن النون في الوقف العارض
    ReciterErrPatern(
        f"R:<e,t0:{ph.noon}$>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                len(pred_g) > 1 and pred_g[-1] not in phg.harakat
            )
        },
        error_type="tajweed",
        speech_error_type="insert",
        inserted_tajweed_rules=(TajweedRuleType.MOSHADAD_NOON,),
    ),
    # مط الميم  في الوقف العارض
    ReciterErrPatern(
        f"R:<e,t0:{ph.meem}$>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                len(pred_g) > 1 and pred_g[-1] not in phg.harakat
            )
        },
        error_type="tajweed",
        speech_error_type="insert",
        inserted_tajweed_rules=(TajweedRuleType.MOSHADAD_MEEM,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # TODO: be specif about the inserted phonemes before
    ReciterErrPatern(
        f"R:<i:.><e,t0:[^{ph.meem}{ph.noon}]>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.IDGHAM_KAMEL in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.IZHAR,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # الألفات السبعة
    ReciterErrPatern(
        f"R:<i:{ph.alif}><e,t0:.>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.SKOON_MOSTATEEL_MID_DELETE in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.SKOON_MOSTATEEL_END_ADD,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    # حذف الحرف الأول من الملقتثيان الساكنان
    ReciterErrPatern(
        f"R:<i:[{ph.alif}{ph.waw_madd}{ph.yaa_madd}]><i:{ph.hamza}?><e,t0:.>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.DELETE_FIRST_ILTIQAA_SAKENAYN in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        replaced_tajweed_rules=(TajweedRuleType.NORMAL_MADD,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    #  إضافة همزة الوصل وسطا
    ReciterErrPatern(
        f"R:<i:{ph.hamza}><e,t0:.>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                TajweedRuleType.HAMZAT_WASL_DELETE in rule_types
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        inserted_tajweed_rules=(TajweedRuleType.HAMZAT_WASL_INSERT,),
    ),
    # -----------------------------------------------------------------
    # -----------------------------------------------------------------
    #  إجتماع همزتان والثانية منهما ساكنة
    ReciterErrPatern(
        f"R:<e:^{ph.hamza}><r,t1:{ph.hamza}>",
        check_group={
            "t1": lambda ref_g, pred_g, rule_types: any(
                t in rule_types
                for t in (
                    TajweedRuleType.ILTIQAA_HAMZATAN_SECOND_MADD_WAW,
                    TajweedRuleType.ILTIQAA_HAMZATAN_SECOND_MADD_YAA,
                )
            )
        },
        error_type="tajweed",
        speech_error_type="replace",
        inserted_tajweed_rules=(),
    ),
]


def explain_error(
    uthmani_text: str,
    ref_ph_text: str,
    predicted_ph_text: str,
    mappings: PhonetizerMappings,
) -> list[ReciterError]:
    """Explain errors in a predicted phonetic transcription compared to the reference.

    This function performs a detailed alignment between the reference (correct) phonetic
    transcription and a predicted transcription (e.g., from a speech recognition system
    or a learner's recitation). It breaks both strings into phoneme groups (using
    `chunck_phonemes`) and aligns them using Levenshtein opcodes on the first character
    of each group. For each aligned group, it checks for:
        - Insertions, deletions, or substitutions of whole groups.
        - Tajweed rule violations (e.g., incorrect Madd length, missing Qalqalah or Ghonnah).
        - Mismatches in short vowels (harakat) or other diacritics.
        - Special phonetic marks (Imala, Sakt, etc.) – currently placeholders.

    The function uses the provided `mappings` to locate each error in the original
    Uthmani text and to associate Tajweed rules with reference phoneme groups.
    The result is a list of `ReciterError` objects that can be used for feedback,
    error analysis, or pronunciation training.

    Args:
        uthmani_text: The original Uthmani script text (used to locate the error source).
        ref_ph_text: The reference phonetic string (correct recitation), as produced by
                     `quran_phonetizer` or a similar function.
        predicted_ph_text: The predicted phonetic string to be evaluated.
        mappings: A list of `MappingPos` objects that link each Uthmani character to its
                  corresponding range(s) in the reference phonetic string. This mapping
                  must cover the entire `ref_ph_text` and be consistent (no phonetic index
                  maps to two different Uthmani indices).

    Returns:
        A list of `ReciterError` dataclass instances, each describing a single error.
        The list is ordered by the occurrence of errors along the phonetic sequence.
        Each error contains:
            - Uthmani and phonetic positions (start, end) where the error occurs.
            - Error type: "tajweed", "normal", or "tashkeel".
            - Speech error type: "insert", "delete", or "replace".
            - Expected and predicted phonetic substrings.
            - For tajweed errors: expected/predicted lengths (if applicable) and the
              relevant Tajweed rules (reference, replaced, missing).
        Errors are not merged; every mismatch in a phoneme group produces at least one error.

    Raises:
        ValueError: If the same phonetic index is mapped to multiple Uthmani indices
                    (inconsistent mapping) or if an unsupported `correctness_type` is
                    encountered in a Tajweed rule.

    Examples:
        Basic usage with a single word:
            >>> moshaf = MoshafAttributes(...)
            >>> uth_text = "قَالُوٓا۟"
            >>> ref_out = quran_phonetizer(uth_text, moshaf)
            >>> pred_text = "كالۥۥ"
            >>> errors = explain_error(uth_text, ref_out.phonemes, pred_text, ref_out.mappings)
            >>> for err in errors:
            ...     print(err.error_type, err.speech_error_type, err.expected_ph, err.preditected_ph)
            tajweed replace اااااا ۥۥ
            tashkeel delete لُ ل

        Example showing a missing Qalqalah:
            >>> uth_text = "ٱلْحَقُّ"
            >>> ref_out = quran_phonetizer(uth_text, moshaf)
            >>> pred_text = "ءَلحقق"
            >>> errors = explain_error(uth_text, ref_out.phonemes, pred_text, ref_out.mappings)
            >>> for err in errors:
            ...     if err.error_type == 'tajweed' and err.ref_tajweed_rules:
            ...         print(err.ref_tajweed_rules[0].name.en)
            Qalqalah

        Example with a Madd error (Lazem Madd):
            >>> uth_text = "الٓمٓ"
            >>> ref_out = quran_phonetizer(uth_text, moshaf)
            >>> pred_text = "ءَلِف لَاااااممممِۦۦۦۦۦۦم"
            >>> errors = explain_error(uth_text, ref_out.phonemes, pred_text, ref_out.mappings)
            >>> for err in errors:
            ...     if err.ref_tajweed_rules:
            ...         rule = err.ref_tajweed_rules[0]
            ...         print(rule.name.en, err.expected_len, err.predicted_len)
            Lazem Madd 6 5

    Notes:
        - The alignment is performed on the **first character** of each phoneme group.
          This works because the first character is the base consonant or vowel, and the
          rest of the group contains diacritics or lengthening marks. However, it means
          that errors involving only the diacritics of an otherwise correctly pronounced
          base will be caught in the "equal" branch (via tashkeel or tajweed checks).
        - Inserted groups that have no corresponding reference are given a zero‑width
          Uthmani position (start = end) based on the nearest preceding reference group.
          This is a heuristic and may be refined in the future.
        - The function contains TODOs for improving the precision of Uthmani positions
          in insertions and for handling special phonetic marks like Imala and Sakt.
    """
    ref_ph_groups = chunck_phonemes(ref_ph_text)
    pred_ph_groups = chunck_phonemes(predicted_ph_text)

    ref_ph_to_uthmani = mappings.ph_to_uth
    ref_ph_groups_tajweed_rules = get_ref_phonetic_groups_tajweed_rules(
        ref_ph_text,
        ref_ph_groups=ref_ph_groups,
        mappings=mappings,
    )
    # Aligning Phonemes groups using first chat of  every one
    alignments = align_phonemes_groups(ref_ph_groups, pred_ph_groups)
    errors = []
    pred_ph_start = 0
    ref_ph_start = 0
    pred_ph_end = 0
    ref_ph_end = 0

    # Generic reciter error patterns
    ref_group_metas = [[t[1] for t in s] for s in ref_ph_groups_tajweed_rules]
    covered_alignments: set[PhonemesGroupsAligment] = set()
    for err_pat in ERR_PATERNS:
        matches = err_pat.find_all(
            ref_ph_groups,
            pred_ph_groups,
            alignments,
            ref_group_metas,
            ref_ph_to_uthmani,
        )
        errors.extend(matches.errors)
        covered_alignments.update(matches.covered_alignments)

    for align in alignments:
        if align.ref_idx < len(ref_ph_groups):
            ref_ph = ref_ph_groups[align.ref_idx]
        else:
            ref_ph = ""
        if align.pred_idx < len(pred_ph_groups):
            pred_ph = pred_ph_groups[align.pred_idx]
        else:
            pred_ph = ""
        pred_ph_end = pred_ph_start + len(pred_ph)

        if align.op_type != "insert":
            ref_ph_end = ref_ph_start + len(ref_ph)

        skip_align = False
        if align in covered_alignments:
            pred_ph_start = pred_ph_end
            ref_ph_start = ref_ph_end
            skip_align = True

        if align.op_type != "insert":
            uthmani_pos = (
                ref_ph_to_uthmani[ref_ph_start],
                ref_ph_to_uthmani[ref_ph_end - 1] + 1,
            )
            ph_pos = (ref_ph_start, ref_ph_end)
        else:
            # TODO: Make the uthmani posision more precise. Now we bound it to the aligments
            uthmani_pos = (
                ref_ph_to_uthmani[ref_ph_start],
                ref_ph_to_uthmani[ref_ph_start],
            )
            ph_pos = (ref_ph_start, ref_ph_start)

        if align.op_type == "insert" and not skip_align:
            errors.append(
                ReciterError(
                    uthmani_pos=uthmani_pos,
                    ph_pos=ph_pos,
                    error_type="normal",
                    speech_error_type="insert",
                    expected_ph="",
                    preditected_ph=pred_ph,
                )
            )

        elif align.op_type == "replace" and not skip_align:
            if ref_ph_groups_tajweed_rules[align.ref_idx]:
                errors.append(
                    ReciterError(
                        uthmani_pos=uthmani_pos,
                        ph_pos=ph_pos,
                        error_type="tajweed",
                        speech_error_type="replace",
                        expected_ph=ref_ph,
                        preditected_ph=pred_ph,
                        ref_tajweed_rules=to_explained_tajweed_rules(
                            ref_ph_groups_tajweed_rules[align.ref_idx]
                        ),
                    )
                )
            else:
                # No Tajweed Rule associated
                errors.append(
                    ReciterError(
                        uthmani_pos=uthmani_pos,
                        ph_pos=ph_pos,
                        error_type="normal",
                        speech_error_type="replace",
                        expected_ph=ref_ph,
                        preditected_ph=pred_ph,
                    )
                )

        elif align.op_type == "delete" and not skip_align:
            errors.append(
                ReciterError(
                    uthmani_pos=uthmani_pos,
                    ph_pos=ph_pos,
                    error_type="tajweed"
                    if ref_ph_groups_tajweed_rules[align.ref_idx]
                    else "normal",
                    speech_error_type="delete",
                    expected_ph=ref_ph,
                    preditected_ph="",
                    ref_tajweed_rules=to_explained_tajweed_rules(
                        ref_ph_groups_tajweed_rules[align.ref_idx]
                    ),
                )
            )
        elif align.op_type == "equal":
            if ref_ph == pred_ph:
                ...
            # We have Tajweed rule
            elif ref_ph_groups_tajweed_rules[align.ref_idx] and not skip_align:
                descriptive_rules = [
                    (taj, meta)
                    for taj, meta in ref_ph_groups_tajweed_rules[align.ref_idx]
                    if taj.correctness == "descriptive"
                ]
                for taj_rule, taj_meta in ref_ph_groups_tajweed_rules[align.ref_idx]:
                    exp_len = -1
                    pred_len = -1
                    missing_taj_rules = []
                    replaced_taj_rules = []
                    if taj_rule.correctness == "count":
                        pred_len = taj_rule.count(ref_ph, pred_ph)
                        exp_len = taj_meta.golden_len
                        if pred_len != exp_len:
                            replaced_taj_rules.append((taj_rule, taj_meta))
                    elif taj_rule.correctness == "match":
                        if not taj_rule.match(ref_ph, pred_ph):
                            missing_taj_rules.append((taj_rule, taj_meta))
                    elif taj_rule.correctness == "descriptive":
                        ...
                    else:
                        raise ValueError(
                            f"Invalid mathing type: `{taj_rule.correctness}`. Available: `match`, `count`, `descriptive`"
                        )
                    if replaced_taj_rules or missing_taj_rules:
                        errors.append(
                            ReciterError(
                                uthmani_pos=uthmani_pos,
                                ph_pos=ph_pos,
                                error_type="tajweed",
                                speech_error_type="replace",  # TODO: make it compliant with speech typedelete
                                expected_ph=ref_ph,
                                preditected_ph=pred_ph,
                                expected_len=exp_len,
                                predicted_len=pred_len,
                                ref_tajweed_rules=to_explained_tajweed_rules(
                                    [(taj_rule, taj_meta)] + descriptive_rules
                                ),
                                missing_tajweed_rules=to_explained_tajweed_rules(
                                    missing_taj_rules
                                ),
                            )
                        )
                    # أخطاء التشكيل
                    if ref_ph[-1] in phg.harakat and pred_ph[-1] != ref_ph[-1]:
                        errors.append(
                            get_tasshkeel_error(
                                ref_ph=ref_ph,
                                pred_ph=pred_ph,
                                uthmani_pos=uthmani_pos,
                                ph_pos=ph_pos,
                                ref_tajweed_rules=to_explained_tajweed_rules(
                                    descriptive_rules
                                ),
                            )
                        )

            elif (ref_ph[-1] in phg.harakat and ref_ph[-1] != pred_ph[-1]) or (
                pred_ph[-1] in phg.harakat and ref_ph[-1] not in phg.harakat
            ):
                # Tashkeel (Harakat)
                errors.append(
                    get_tasshkeel_error(
                        ref_ph=ref_ph,
                        pred_ph=pred_ph,
                        uthmani_pos=uthmani_pos,
                        ph_pos=ph_pos,
                    )
                )

            # TODO: imala, sakt, dammao momala
            elif ref_ph_groups[align.ref_idx][-1] in phg.residuals:
                ...

            elif not skip_align:
                # This may be mismatch in pred ref phonemes count but needs recheck
                errors.append(
                    ReciterError(
                        uthmani_pos=uthmani_pos,
                        ph_pos=ph_pos,
                        error_type="normal",
                        speech_error_type="replace",  # TODO: make it compliant with speech typedelete
                        expected_ph=ref_ph,
                        preditected_ph=pred_ph,
                    )
                )

        pred_ph_start = pred_ph_end
        ref_ph_start = ref_ph_end

    return errors
