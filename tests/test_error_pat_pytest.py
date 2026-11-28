import pytest

from quran_transcript import alphabet as alph
from quran_transcript.phonetics.error_pat import (
    PhonemesGroupsAligment,
    ReciterErrPatern,
    ReciterErrPatParsingError,
    _encode_alignments,
)
from quran_transcript.phonetics.tajweed_rulses import (
    TajweedRuleMetadata,
    TajweedRuleType,
)

PH = alph.phonetics
QAF = PH.qaf
KAF = PH.kaf
FATHA = PH.fatha
ALIF = PH.alif
MEEM = PH.meem


def align(op_type, ref_idx, pred_idx) -> PhonemesGroupsAligment:
    return PhonemesGroupsAligment(
        op_type=op_type,
        ref_idx=ref_idx,
        pred_idx=pred_idx,
    )


def meta(
    rule_type: TajweedRuleType,
    pivot: tuple[int, int] = (0, 1),
    uth_pivot: tuple[int, int] = (-1, -1),
    uth_deps: list[tuple[int, int]] | None = None,
) -> TajweedRuleMetadata:
    return TajweedRuleMetadata(
        pivot=pivot,
        deps=[],
        uth_pivot=uth_pivot,
        uth_deps=[] if uth_deps is None else uth_deps,
        tag="tag",
        rule_type=rule_type,
    )


# ---------------------------------------------------------------- Parser


@pytest.mark.parametrize(
    "pat",
    [
        r"R:<e:ABC>",
        r"R:<e,t0:ABC>",
        r"R:<e,t0:ABC><i:D>",
        r"R:<d,t2:E>",
        r"R:<r,t3:X>",
        r"R:<e,t0:A><e,t1:B>",
        r"R:<e,t0:A><i,t1:B>",
    ],
)
def test_parser_valid_patterns(pat):
    err_pat = ReciterErrPatern(pat)
    assert err_pat.re_pat.pattern


def test_parser_rejects_repeated_tag_name():
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(
            r"R:<e,t0:A><e,t0:B>",
            check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
        )


def test_parser_accepts_named_insert_without_rule():
    err_pat = ReciterErrPatern(r"R:<i,t0:A>")
    assert err_pat.re_pat.pattern == "iA"


def test_parser_allows_check_group_on_insert_tag():
    err_pat = ReciterErrPatern(
        r"R:<i,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )
    assert err_pat.re_pat.pattern == "iA"


def test_parser_rejects_unknown_check_group_key():
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(
            r"R:<e,t0:A>",
            check_group={
                "t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types,
                "t1": lambda ref, pred, rule_types: True,
            },
        )


def test_find_all_matches_check_group_accepts():
    ref_ph_groups = ["A", "B", "C"]
    pred_ph_groups = ["A", "B", "X"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("replace", 2, 2),
    ]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:AB><r,t1:X>",
        check_group={"t0": lambda ref, pred, rule_types: ref == "AB"},
    )

    matches = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[], [], []],
        ref_ph_to_uthmani=[0, 1, 2, 3],
    )
    assert len(matches.errors) == 1


def test_find_all_matches_check_group_rejects():
    ref_ph_groups = ["A", "B", "C"]
    pred_ph_groups = ["A", "B", "X"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("replace", 2, 2),
    ]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:AB><r,t1:X>",
        check_group={"t0": lambda ref, pred, rule_types: ref == "CD"},
    )

    matches = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[], [], []],
        ref_ph_to_uthmani=[0, 1, 2, 3],
    )
    assert matches.errors == []
    assert matches.covered_alignments == frozenset()


def test_find_all_matches_check_group_on_insert_tag_sees_empty_ref():
    seen = []
    err_pat = ReciterErrPatern(
        r"R:<i,t0:B><e,t1:A>",
        check_group={
            "t0": lambda ref, pred, rule_types: (
                seen.append((ref, pred, rule_types)) or True
            )
        },
    )

    matches = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["B", "A"],
        ph_groups_align=[align("insert", 0, 0), align("equal", 0, 1)],
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 1],
    )
    assert len(matches.errors) == 1
    assert seen == [("", "B", [])]


def test_find_all_matches_check_group_receives_rule_types():
    seen = []
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={
            "t0": lambda ref, pred, rule_types: (
                seen.append(rule_types) or True
            )
        },
    )

    err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A"],
        ph_groups_align=[align("equal", 0, 0)],
        ref_group_rules=[
            [
                meta(TajweedRuleType.NORMAL_MADD),
                meta(TajweedRuleType.QALQALAH),
            ]
        ],
        ref_ph_to_uthmani=[0, 1],
    )

    assert seen == [
        [TajweedRuleType.NORMAL_MADD, TajweedRuleType.QALQALAH]
    ]


def test_find_all_matches_err_tag_anchors_insert_tag():
    err_pat = ReciterErrPatern(
        r"R:<i,t0:B><e,t1:A>",
        err_tag="t0",
    )

    matches = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["B", "A"],
        ph_groups_align=[align("insert", 0, 0), align("equal", 0, 1)],
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 1],
    )
    assert len(matches.errors) == 1
    err = matches.errors[0]
    assert err.expected_ph == ""
    assert err.preditected_ph == "B"
    assert err.ph_pos == (0, 0)
    assert err.uthmani_pos == (0, 0)
    assert matches.covered_alignments == frozenset(
        [align("insert", 0, 0), align("equal", 0, 1)]
    )


@pytest.mark.parametrize(
    "pat",
    [
        r"R:abc<e:A>",
        r"R:<e:A>abc",
        r"R:<e:A>abc<e:B>",
        r"R:<e:A>>",
        r"R:",
    ],
)
def test_parser_rejects_disconnected_or_empty_patterns(pat):
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(pat)


def test_parser_requires_r_prefix():
    with pytest.raises(AssertionError):
        ReciterErrPatern(r"<e:A>")


def test_parser_rejects_empty_tag_pattern():
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(r"R:<e:>")


def test_parser_allows_empty_matching_tag():
    err_pat = ReciterErrPatern(rf"R:<e:{ALIF}?>")
    assert err_pat.re_pat.pattern


def test_parser_allows_empty_matching_tag_with_check_group():
    err_pat = ReciterErrPatern(
        rf"R:<e,t0:{ALIF}?>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )
    assert err_pat.re_pat.pattern


def test_find_all_optional_tag_present_infers_insert():
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A><i:B?>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A", "B"],
        ph_groups_align=[align("equal", 0, 0), align("insert", 1, 1)],
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1, 2],
    ).errors
    assert len(errors) == 1
    assert errors[0].speech_error_type == "insert"
    assert errors[0].preditected_ph == "AB"


def test_find_all_optional_tag_absent_infers_replace():
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A><i:B?>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A", "C"],
        ph_groups_align=[align("equal", 0, 0), align("insert", 1, 1)],
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1, 2],
    ).errors
    assert len(errors) == 1
    assert errors[0].speech_error_type == "replace"
    assert errors[0].preditected_ph == "A"


def test_parser_rejects_invalid_tag_regex():
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(r"R:<e:[ا>")


def test_parser_rejects_check_group_tag_absent_from_pattern():
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(
            r"R:<e:A>",
            check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
        )


def test_parser_rejects_unknown_err_tag():
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(
            r"R:<e,t0:A>",
            check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
            err_tag="t1",
        )


# ------------------------------------------------------- Pattern compilation


def test_pattern_compilation_expands_each_atom():
    err_pat = ReciterErrPatern(
        r"R:<e,t0:ABC><i:D>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )
    assert err_pat.re_pat.pattern == r"eAeBeCiD"


def test_pattern_compilation_keeps_tags_separate():
    err_pat = ReciterErrPatern(r"R:<e,t0:A><e,t1:B>")
    assert err_pat.re_pat.pattern == r"eAeB"
    assert err_pat.re_pat.fullmatch("eAeB") is not None


def test_pattern_compilation_expands_optional_atom():
    err_pat = ReciterErrPatern(r"R:<e,t0:D?>")
    assert err_pat.re_pat.pattern == r"(?:eD)?"
    assert err_pat.re_pat.fullmatch("") is not None
    assert err_pat.re_pat.fullmatch("eD") is not None


def test_pattern_compilation_expands_zero_width_anchors():
    err_pat = ReciterErrPatern(r"R:<e,t0:^C$>")
    assert err_pat.re_pat.pattern == r"^eC$"
    assert err_pat.re_pat.fullmatch("eC") is not None
    assert err_pat.re_pat.fullmatch("eAeC") is None


def test_find_all_respects_end_anchor():
    seen = []
    err_pat = ReciterErrPatern(
        r"R:<e,t0:B$>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: (
                seen.append(ref_g) or True
            )
        },
    )

    err_pat.find_all(
        ref_ph_groups=["A", "B"],
        pred_ph_groups=["A", "B"],
        ph_groups_align=[align("equal", 0, 0), align("equal", 1, 1)],
        ref_group_rules=[[], []],
        ref_ph_to_uthmani=[0, 1, 2],
    )

    assert seen == ["B"]


def test_pattern_compilation_tag_names_do_not_add_groups():
    err_pat = ReciterErrPatern(r"R:<e,t0:ABC>")
    assert err_pat.re_pat.pattern == r"eAeBeC"
    assert err_pat.re_pat.groups == 0


@pytest.mark.parametrize(
    "pat",
    [
        r"R:<e,t0:A|B>",
        r"R:<e,t0:(A)\1>",
        r"R:<e,t0:C+>",
        r"R:<e,t0:C*>",
        r"R:<e,t0:C{2}>",
        r"R:<e,t0:C^>",
        r"R:<e,t0:$C>",
        r"R:<e,t0:C$?>",
    ],
)
def test_pattern_compilation_rejects_unpredictable_regex(pat):
    with pytest.raises(ReciterErrPatParsingError):
        ReciterErrPatern(pat, check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types})


# ---------------------------------------------------------------- Encoding


def test_encode_alignments():
    ref_ph_groups = ["A", "B", "C", "E"]
    pred_ph_groups = ["A", "B", "C", "D"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("equal", 2, 2),
        align("insert", 3, 3),
        align("delete", 3, 4),
    ]

    encoded, enc_to_align = _encode_alignments(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
    )

    assert encoded == "eAeBeCiDdE"
    assert enc_to_align == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5]


def test_encode_alignments_uses_reference_for_delete_and_predicted_for_replace():
    ref_ph_groups = ["A"]
    pred_ph_groups = ["B"]

    assert _encode_alignments(
        ref_ph_groups,
        pred_ph_groups,
        [align("replace", 0, 0)],
    ) == ("rB", [0, 0, 1])
    assert _encode_alignments(
        ref_ph_groups,
        pred_ph_groups,
        [align("delete", 0, 0)],
    ) == ("dA", [0, 0, 1])


# ---------------------------------------------------------------- Matching


def test_find_all_equal_then_insert():
    ref_ph_groups = ["A", "B", "C", "E"]
    pred_ph_groups = ["A", "B", "C", "D"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("equal", 2, 2),
        align("insert", 3, 3),
        align("delete", 3, 4),
    ]
    ref_group_rules = [
        [meta(TajweedRuleType.NORMAL_MADD, pivot=(0, 2))],
        [],
        [],
        [],
    ]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:ABC><i:D>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules,
        ref_ph_to_uthmani=[0, 1, 2, 3, 4],
    ).errors

    assert len(errors) == 1
    err = errors[0]
    assert err.expected_ph == "ABC"
    assert err.preditected_ph == "ABCD"
    assert err.ph_pos == (0, 3)
    assert err.uthmani_pos == (0, 3)
    assert err.error_type == "tajweed"
    assert err.speech_error_type == "insert"
    assert err.expected_len == 2
    assert err.predicted_len == 4
    assert [rule.rule_type for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD
    ]


def test_find_all_match_starts_inside_equal_run():
    # All four groups are one equal run. The pattern must still be able to
    # start at C instead of only at the beginning of the run.
    ref_ph_groups = ["A", "B", "C", "D"]
    pred_ph_groups = ["A", "B", "C", "D"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("equal", 2, 2),
        align("equal", 3, 3),
    ]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:C>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[
            [],
            [],
            [meta(TajweedRuleType.NORMAL_MADD, pivot=(2, 3))],
            [],
        ],
        ref_ph_to_uthmani=[0, 1, 2, 3, 4],
    ).errors

    assert len(errors) == 1
    err = errors[0]
    assert err.expected_ph == "C"
    assert err.preditected_ph == "C"
    assert err.ph_pos == (2, 3)
    assert err.uthmani_pos == (2, 3)
    assert [rule.rule_type for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD
    ]


def test_find_all_replace_matches_predicted_side():
    ref_ph_groups = [QAF + FATHA]
    pred_ph_groups = [KAF]
    alignments = [align("replace", 0, 0)]

    errors = ReciterErrPatern(rf"R:<r:{KAF}>").find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 0, 1],
    ).errors
    assert len(errors) == 1
    err = errors[0]
    assert err.expected_ph == QAF + FATHA
    assert err.preditected_ph == KAF
    assert err.error_type == "normal"
    assert err.speech_error_type == "replace"
    assert err.ph_pos == (0, 2)
    assert err.uthmani_pos == (0, 1)

    errors = ReciterErrPatern(rf"R:<r:{QAF}>").find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 0, 1],
    ).errors
    assert errors == []


def test_find_all_delete_matches_reference_side():
    ref_ph_groups = [QAF + FATHA]
    pred_ph_groups: list[str] = []
    alignments = [align("delete", 0, 0)]

    errors = ReciterErrPatern(rf"R:<d:{QAF}>").find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 0, 1],
    ).errors
    assert len(errors) == 1
    err = errors[0]
    assert err.expected_ph == QAF + FATHA
    assert err.preditected_ph == ""
    assert err.speech_error_type == "delete"
    assert err.ph_pos == (0, 2)
    assert err.uthmani_pos == (0, 1)

    errors = ReciterErrPatern(rf"R:<d:{KAF}>").find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 0, 1],
    ).errors
    assert errors == []


def test_find_all_insert_matches_predicted_side():
    ref_ph_groups: list[str] = []
    pred_ph_groups = [MEEM]
    alignments = [align("insert", 0, 0)]

    errors = ReciterErrPatern(rf"R:<i:{MEEM}>").find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[],
        ref_ph_to_uthmani=[0],
    ).errors
    assert len(errors) == 1
    err = errors[0]
    assert err.expected_ph == ""
    assert err.preditected_ph == MEEM
    assert err.speech_error_type == "insert"
    assert err.ph_pos == (0, 0)
    assert err.uthmani_pos == (0, 0)

    errors = ReciterErrPatern(rf"R:<i:{KAF}>").find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[],
        ref_ph_to_uthmani=[0],
    ).errors
    assert errors == []


def test_find_all_multiple_atoms_in_one_tag():
    ref_ph_groups = ["A", "A"]
    pred_ph_groups = ["A", "A", "B"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("insert", 2, 2),
    ]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:AA><i:B>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)], []],
        ref_ph_to_uthmani=[0, 1, 2, 3],
    ).errors
    assert len(errors) == 1
    assert errors[0].expected_ph == "AA"
    assert errors[0].preditected_ph == "AAB"
    assert errors[0].speech_error_type == "insert"


def test_find_all_strict_rule_lookup_failure_skips_match():
    ref_ph_groups = ["A"]
    pred_ph_groups = ["A"]
    alignments = [align("equal", 0, 0)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 1],
    ).errors
    assert errors == []


def test_find_all_strict_rule_lookup_success():
    ref_ph_groups = ["A"]
    pred_ph_groups = ["A"]
    alignments = [align("equal", 0, 0)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1],
    ).errors
    assert len(errors) == 1
    assert errors[0].error_type == "tajweed"
    assert [rule.rule_type for rule in errors[0].ref_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD
    ]


def test_find_all_matches_err_tag_anchors_error_span():
    ref_ph_groups = ["A", "B"]
    pred_ph_groups = ["A", "B"]
    alignments = [align("equal", 0, 0), align("equal", 1, 1)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A><e,t1:B>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types,
            "t1": lambda ref_g, pred_g, rule_types: TajweedRuleType.QALQALAH in rule_types,
        },
        err_tag="t1",
    )

    matches = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[
            [meta(TajweedRuleType.NORMAL_MADD)],
            [meta(TajweedRuleType.QALQALAH, pivot=(1, 2))],
        ],
        ref_ph_to_uthmani=[0, 1, 2],
    )
    assert len(matches.errors) == 1
    err = matches.errors[0]
    assert err.expected_ph == "B"
    assert err.preditected_ph == "B"
    assert err.ph_pos == (1, 2)
    assert err.uthmani_pos == (1, 2)
    assert [rule.rule_type for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.QALQALAH
    ]
    assert matches.covered_alignments == frozenset(alignments)


def test_find_all_matches_empty_err_tag_uses_whole_match():
    ref_ph_groups = ["A", "B"]
    pred_ph_groups = ["A", "B"]
    alignments = [align("equal", 0, 0), align("equal", 1, 1)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A><e,t1:B>",
        check_group={
            "t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types,
            "t1": lambda ref_g, pred_g, rule_types: TajweedRuleType.QALQALAH in rule_types,
        },
    )

    matches = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[
            [meta(TajweedRuleType.NORMAL_MADD)],
            [meta(TajweedRuleType.QALQALAH, pivot=(1, 2))],
        ],
        ref_ph_to_uthmani=[0, 1, 2],
    )
    assert len(matches.errors) == 1
    err = matches.errors[0]
    assert err.expected_ph == "AB"
    assert err.preditected_ph == "AB"
    assert err.ph_pos == (0, 2)
    assert err.uthmani_pos == (0, 2)
    assert [rule.rule_type for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD,
        TajweedRuleType.QALQALAH,
    ]
    assert matches.covered_alignments == frozenset(alignments)


def test_find_all_matches_reports_covered_alignments():
    ref_ph_groups = ["A"]
    pred_ph_groups = ["B", "A"]
    alignments = [align("insert", 0, 0), align("equal", 0, 1)]
    err_pat = ReciterErrPatern(
        r"R:<i:B><e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    matches = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1],
    )
    assert len(matches.errors) == 1
    assert matches.covered_alignments == frozenset(alignments)


def test_find_all_matches_does_not_cover_rejected_match():
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    matches = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A"],
        ph_groups_align=[align("equal", 0, 0)],
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 1],
    )
    assert matches.errors == []
    assert matches.covered_alignments == frozenset()


def test_find_all_matches_does_not_cover_match_without_error():
    err_pat = ReciterErrPatern(r"R:<e:A>")

    matches = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A"],
        ph_groups_align=[align("equal", 0, 0)],
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 1],
    )
    assert matches.errors == []
    assert matches.covered_alignments == frozenset()


def test_find_all_matches_covers_only_consumed_alignments():
    ref_ph_groups = ["A", "B"]
    pred_ph_groups = ["A", "B"]
    alignments = [align("equal", 0, 0), align("equal", 1, 1)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    matches = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)], []],
        ref_ph_to_uthmani=[0, 1, 2],
    )
    assert len(matches.errors) == 1
    assert matches.covered_alignments == frozenset({alignments[0]})


def test_find_all_strict_rule_lookup_uses_union_of_reference_groups():
    ref_ph_groups = ["A", "B"]
    pred_ph_groups = ["A", "B"]
    alignments = [align("equal", 0, 0), align("equal", 1, 1)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:AB>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.QALQALAH in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[], [meta(TajweedRuleType.QALQALAH, pivot=(1, 2))]],
        ref_ph_to_uthmani=[0, 1, 2],
    ).errors
    assert len(errors) == 1


def test_find_all_collects_all_rules_in_matched_span():
    ref_ph_groups = ["A", "B"]
    pred_ph_groups = ["A", "B"]
    alignments = [align("equal", 0, 0), align("equal", 1, 1)]
    err_pat = ReciterErrPatern(r"R:<e:AB>")

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[
            [meta(TajweedRuleType.NORMAL_MADD, pivot=(0, 2))],
            [meta(TajweedRuleType.QALQALAH, pivot=(1, 2))],
        ],
        ref_ph_to_uthmani=[0, 1, 2],
    ).errors
    assert len(errors) == 1
    assert [rule.rule_type for rule in errors[0].ref_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD,
        TajweedRuleType.QALQALAH,
    ]


def test_find_all_includes_static_rule_lists_as_declared():
    ref_ph_groups = ["A"]
    pred_ph_groups = ["A"]
    alignments = [align("equal", 0, 0)]
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
        inserted_tajweed_rules=[
            TajweedRuleType.LEEN_MADD,
            TajweedRuleType.NORMAL_MADD,
        ],
        replaced_tajweed_rules=[TajweedRuleType.NORMAL_MADD],
        missing_tajweed_rules=[TajweedRuleType.LEEN_MADD],
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1],
    ).errors
    assert len(errors) == 1
    err = errors[0]
    assert [rule.rule_type for rule in err.inserted_tajweed_rules] == [
        TajweedRuleType.LEEN_MADD,
        TajweedRuleType.NORMAL_MADD,
    ]
    assert [rule.rule_type for rule in err.replaced_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD
    ]
    assert [rule.rule_type for rule in err.missing_tajweed_rules] == [
        TajweedRuleType.LEEN_MADD
    ]

    for rule in (
        *err.inserted_tajweed_rules,
        *err.replaced_tajweed_rules,
        *err.missing_tajweed_rules,
    ):
        assert rule.ph_pivot == (-1, -1)
        assert rule.ph_deps == []
        assert rule.tag == ""
        assert rule.uth_pivot == (-1, -1)
        assert rule.uth_deps == []
        assert rule.golden_len == -1
        assert rule.name.en


def test_find_all_includes_static_replaced_rule_absent_from_reference():
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
        replaced_tajweed_rules=[TajweedRuleType.IZHAR_NOON],
    )

    errors = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A"],
        ph_groups_align=[align("equal", 0, 0)],
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1],
    ).errors
    assert len(errors) == 1
    err = errors[0]
    assert [rule.rule_type for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD
    ]
    assert [rule.rule_type for rule in err.replaced_tajweed_rules] == [
        TajweedRuleType.IZHAR_NOON
    ]
    assert err.replaced_tajweed_rules[0].ph_pivot == (-1, -1)
    assert err.replaced_tajweed_rules[0].uth_pivot == (-1, -1)
    assert err.replaced_tajweed_rules[0].golden_len == -1


def test_find_all_fills_expected_and_predicted_lengths_for_madd():
    ref_ph_groups = [QAF + FATHA, ALIF + ALIF]
    pred_ph_groups = [QAF + FATHA, ALIF]
    alignments = [align("equal", 0, 0), align("equal", 1, 1)]
    err_pat = ReciterErrPatern(
        rf"R:<e,t0:{QAF}{ALIF}>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
    )

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[
            [],
            [
                meta(
                    TajweedRuleType.NORMAL_MADD,
                    pivot=(2, 4),
                    uth_pivot=(1, 2),
                )
            ],
        ],
        ref_ph_to_uthmani=[0, 0, 1, 1, 2],
    ).errors
    assert len(errors) == 1
    err = errors[0]
    assert err.expected_ph == QAF + FATHA + ALIF + ALIF
    assert err.preditected_ph == QAF + FATHA + ALIF
    assert err.ph_pos == (0, 4)
    assert err.uthmani_pos == (0, 2)
    assert err.expected_len == 2
    assert err.predicted_len == 3
    assert err.ref_tajweed_rules[0].golden_len == 2
    assert err.ref_tajweed_rules[0].uth_pivot == (1, 2)


def test_find_all_skips_plain_equal_match_without_rules():
    err_pat = ReciterErrPatern(r"R:<e:A>")

    errors = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A"],
        ph_groups_align=[align("equal", 0, 0)],
        ref_group_rules=[[]],
        ref_ph_to_uthmani=[0, 1],
    ).errors
    assert errors == []


def test_find_all_is_non_overlapping():
    ref_ph_groups = ["A", "B", "A", "B"]
    pred_ph_groups = ["A", "B", "A", "B"]
    alignments = [
        align("equal", 0, 0),
        align("insert", 1, 1),
        align("equal", 2, 2),
        align("insert", 3, 3),
    ]
    err_pat = ReciterErrPatern(r"R:<e:A><i:B>")

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[], [], [], []],
        ref_ph_to_uthmani=[0, 1, 2, 3, 4],
    ).errors
    assert len(errors) == 2
    assert errors[0].expected_ph == "A"
    assert errors[0].preditected_ph == "AB"
    assert errors[1].expected_ph == "A"
    assert errors[1].preditected_ph == "AB"


def test_find_all_rejects_tag_spanning_another_op():
    ref_ph_groups = ["A", "B"]
    pred_ph_groups = ["A", "B", "C"]
    alignments = [
        align("equal", 0, 0),
        align("equal", 1, 1),
        align("insert", 2, 2),
    ]
    err_pat = ReciterErrPatern(r"R:<e:ABC>")
    assert err_pat.re_pat.fullmatch("eAeBiC") is None

    errors = err_pat.find_all(
        ref_ph_groups,
        pred_ph_groups,
        alignments,
        ref_group_rules=[[], []],
        ref_ph_to_uthmani=[0, 1, 2],
    ).errors
    assert errors == []


def test_find_all_explicit_error_and_speech_types_override_detection():
    err_pat = ReciterErrPatern(
        r"R:<e,t0:A>",
        check_group={"t0": lambda ref_g, pred_g, rule_types: TajweedRuleType.NORMAL_MADD in rule_types},
        error_type="tashkeel",
        speech_error_type="delete",
        missing_tajweed_rules=[TajweedRuleType.NORMAL_MADD],
    )

    errors = err_pat.find_all(
        ref_ph_groups=["A"],
        pred_ph_groups=["A"],
        ph_groups_align=[align("equal", 0, 0)],
        ref_group_rules=[[meta(TajweedRuleType.NORMAL_MADD)]],
        ref_ph_to_uthmani=[0, 1],
    ).errors
    assert len(errors) == 1
    assert errors[0].error_type == "tashkeel"
    assert errors[0].speech_error_type == "delete"
    assert [rule.rule_type for rule in errors[0].missing_tajweed_rules] == [
        TajweedRuleType.NORMAL_MADD
    ]
