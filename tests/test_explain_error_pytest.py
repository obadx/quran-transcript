import pytest

from quran_transcript import (
    Aya,
    MoshafAttributes,
    ReciterError,
    chunck_phonemes,
    explain_error,
    quran_phonetizer,
)
from quran_transcript.phonetics.error_explainer import (
    get_ref_phonetic_groups_tajweed_rules,
)
from quran_transcript.phonetics.tajweed_rulses import TajweedRuleType


@pytest.fixture(scope="module")
def moshaf():
    return MoshafAttributes(
        rewaya="hafs",
        madd_monfasel_len=4,
        madd_mottasel_len=4,
        madd_mottasel_waqf=4,
        madd_aared_len=4,
    )


@pytest.fixture(scope="module")
def moshaf_meem():
    """Same as ``moshaf`` but recites the meem mokhfah as a meem."""
    return MoshafAttributes(
        rewaya="hafs",
        madd_monfasel_len=4,
        madd_mottasel_len=4,
        madd_mottasel_waqf=4,
        madd_aared_len=4,
        meem_mokhfah="meem",
    )


@pytest.mark.parametrize(
    "uthmani_text,predicted_text",
    [
        # test 1
        ("أَنْعَمْتَ", "ءَنعَمتُ"),
        # test 2
        ("ٱلْجِنَّةِ", "ءَلجِننننه"),
        # test 3
        ("لَكَ", "لَكَا"),
        # test 4
        ("لَفِى", "لَفِ"),
    ],
)
def test_explain_error_cases(uthmani_text, predicted_text, moshaf):
    ref_ph_out = quran_phonetizer(uthmani_text, moshaf, remove_spaces=True)
    print(uthmani_text)
    print(predicted_text)
    errors = explain_error(
        uthmani_text=uthmani_text,
        ref_ph_text=ref_ph_out.phonemes,
        predicted_ph_text=predicted_text,
        mappings=ref_ph_out.mappings,
    )

    assert errors, "Expected at least one ReciterError for the notebook cases."

    # Basic sanity checks on error positions
    for err in errors:
        assert 0 <= err.uthmani_pos[0] <= err.uthmani_pos[1] <= len(uthmani_text)
        assert 0 <= err.ph_pos[0] <= err.ph_pos[1] <= len(ref_ph_out.phonemes)


def test_error_pattern_dominates_generic_errors_in_its_span(moshaf):
    uthmani_text = "مَن يَعْمَلْ"
    predicted_text = "مَنيَعمَل"

    ref_ph_out = quran_phonetizer(uthmani_text, moshaf, remove_spaces=True)
    errors = explain_error(
        uthmani_text=uthmani_text,
        ref_ph_text=ref_ph_out.phonemes,
        predicted_ph_text=predicted_text,
        mappings=ref_ph_out.mappings,
    )

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "tajweed"
    assert err.speech_error_type == "replace"
    assert err.uthmani_pos == (4, 6)
    assert err.ph_pos == (2, 6)
    assert err.expected_ph == "يييَ"
    assert err.preditected_ph == "نيَ"
    assert [rule.rule_type for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.IDGHAM_GONNAH_NOON
    ]
    assert [rule.rule_type for rule in err.replaced_tajweed_rules] == [
        TajweedRuleType.IZHAR_NOON
    ]


def test_normal_madd_rule_is_attached_to_the_last_phoneme_group(moshaf):
    uthmani_text = "قَالُوٓا۟"
    predicted_text = "قَاالُۥ"

    ref_ph_out = quran_phonetizer(uthmani_text, moshaf, remove_spaces=True)
    ref_ph_groups = chunck_phonemes(ref_ph_out.phonemes)

    rules = get_ref_phonetic_groups_tajweed_rules(
        ref_ph_out.phonemes,
        ref_ph_groups=ref_ph_groups,
        mappings=ref_ph_out.mappings,
    )

    assert len(rules) == len(ref_ph_groups)
    assert ref_ph_groups == ["قَ", "اا", "لُ", "ۥۥ"]
    assert rules[1][0][0].rule_type == TajweedRuleType.NORMAL_MADD
    assert rules[1][0][1].pivot == (2, 4)
    assert rules[3][0][0].rule_type == TajweedRuleType.NORMAL_MADD
    assert rules[3][0][1].pivot == (6, 8)
    assert rules[3][0][1].uth_pivot == (5, 6)

    errors = explain_error(
        uthmani_text=uthmani_text,
        ref_ph_text=ref_ph_out.phonemes,
        predicted_ph_text=predicted_text,
        mappings=ref_ph_out.mappings,
    )

    assert len(errors) == 1
    err = errors[0]
    assert err.error_type == "tajweed"
    assert err.speech_error_type == "replace"
    assert err.expected_ph == "ۥۥ"
    assert err.preditected_ph == "ۥ"
    assert err.expected_len == 2
    assert err.predicted_len == 1
    assert err.uthmani_pos == (5, 6)
    assert err.ph_pos == (6, 8)
    assert err.ref_tajweed_rules[0].rule_type == TajweedRuleType.NORMAL_MADD
    assert err.ref_tajweed_rules[0].ph_pivot == (6, 8)
    assert err.ref_tajweed_rules[0].uth_pivot == (5, 6)


def test_pivotless_rules_do_not_leak_into_the_last_phoneme_group(moshaf):
    """Rules whose pivot was rejected by ``insert_tajweed_cond`` must not be
    attached to the last phoneme group through the metadata list's ``-1``
    index.

    This is the Aya(7, 37) case: the IDGHAM_KAMEL dependency at ``هُم مِّنَ``
    and the TASHDEED dependency at ``ٱللَّهِ`` used to be stored at the last
    metadata index and were reported as extra errors on the final ``ب``.
    """
    uthmani_text = Aya(7, 37).get_by_imlaey_words(0, 15).uthmani
    predicted_text = (
        "فَمَنءَظلَمُمِممممَنِفتَرَااعَلَللَااهِكَذِبَنءَوكَذذَبَبِ"
        "ءَاايَااتِهِۦۦۦۦءُلَااءِكَيَنَاالُهُمنَصِۦۦبُهُممممِنَلكِتَاااب"
    )

    ref_ph_out = quran_phonetizer(uthmani_text, moshaf, remove_spaces=True)

    assert all(
        rule.pivot[0] != -1
        for rules in ref_ph_out.mappings.ph_to_taj_rule_metas
        for rule in rules
    )

    errors = explain_error(
        uthmani_text=uthmani_text,
        ref_ph_text=ref_ph_out.phonemes,
        predicted_ph_text=predicted_text,
        mappings=ref_ph_out.mappings,
    )

    assert [
        (err.uthmani_pos, err.expected_ph, err.preditected_ph) for err in errors
    ] == [
        ((93, 94), "اااا", "اا"),
        ((137, 138), "اااا", "ااا"),
        ((138, 139), "بڇ", "ب"),
    ]
    assert [rule.rule_type for err in errors for rule in err.ref_tajweed_rules] == [
        TajweedRuleType.MOTTASEL_MADD,
        TajweedRuleType.AARED_MADD,
        TajweedRuleType.QALQALAH,
    ]


# ---------------------------------------------------------------------------
# Ground truth for every example in tests/test_explain_error_api.py.
#
# The `expected` values are the frozen output of `explain_error`. They are
# generated by running the code, never hand-written. After an intentional
# behavior change regenerate them with:
#
#     uv run tests/generate_ground_truth.py
#
# and review the diff of this file.


def _error_signature(err: ReciterError) -> dict:
    """Freeze every user-visible field of a `ReciterError` for comparison."""
    return {
        "error_type": err.error_type,
        "speech_error_type": err.speech_error_type,
        "uthmani_pos": err.uthmani_pos,
        "ph_pos": err.ph_pos,
        "expected_ph": err.expected_ph,
        "preditected_ph": err.preditected_ph,
        "expected_len": err.expected_len,
        "predicted_len": err.predicted_len,
        "ref_rules": [rule.rule_type.name for rule in err.ref_tajweed_rules],
        "inserted_rules": [rule.rule_type.name for rule in err.inserted_tajweed_rules],
        "replaced_rules": [rule.rule_type.name for rule in err.replaced_tajweed_rules],
        "missing_rules": [rule.rule_type.name for rule in err.missing_tajweed_rules],
    }


API_GROUND_TRUTH = [
    # GROUND TRUTH BEGIN (generated -- do not edit)
    # normal madd len 1 error
    pytest.param(
        'قَالُوٓا۟',
        'قَاالُۥ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (5, 6),
                "ph_pos": (6, 8),
                "expected_ph": 'ۥۥ',
                "preditected_ph": 'ۥ',
                "expected_len": 2,
                "predicted_len": 1,
                "ref_rules": ['NORMAL_MADD', 'SKOON_MOSTADEER_DELETE'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='normal-madd-len-1',
    ),

    # مد طبيعي + تبديل + تشكيل (حذف الساكن)
    pytest.param(
        'قَالُوٓا۟',
        'كالۥۥ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'normal',
                "speech_error_type": 'replace',
                "uthmani_pos": (0, 2),
                "ph_pos": (0, 2),
                "expected_ph": 'قَ',
                "preditected_ph": 'ك',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 4),
                "expected_ph": 'اا',
                "preditected_ph": 'ا',
                "expected_len": 2,
                "predicted_len": 1,
                "ref_rules": ['NORMAL_MADD'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'delete',
                "uthmani_pos": (3, 5),
                "ph_pos": (4, 6),
                "expected_ph": 'لُ',
                "preditected_ph": 'ل',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='madd-tabdeel-tashkeel',
    ),

    # متغير مع إضافة فاء
    pytest.param(
        'قَالُوٓا۟',
        'فكالۥۥ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'normal',
                "speech_error_type": 'insert',
                "uthmani_pos": (0, 0),
                "ph_pos": (0, 0),
                "expected_ph": '',
                "preditected_ph": 'ف',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'normal',
                "speech_error_type": 'replace',
                "uthmani_pos": (0, 2),
                "ph_pos": (0, 2),
                "expected_ph": 'قَ',
                "preditected_ph": 'ك',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 4),
                "expected_ph": 'اا',
                "preditected_ph": 'ا',
                "expected_len": 2,
                "predicted_len": 1,
                "ref_rules": ['NORMAL_MADD'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'delete',
                "uthmani_pos": (3, 5),
                "ph_pos": (4, 6),
                "expected_ph": 'لُ',
                "preditected_ph": 'ل',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='madd-tabdeel-tashkeel-fa',
    ),

    # متغير مع إضافة فاء وتقطيع
    pytest.param(
        'قَالُوٓا۟',
        'فكۥۥلۥۥ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'normal',
                "speech_error_type": 'insert',
                "uthmani_pos": (0, 0),
                "ph_pos": (0, 0),
                "expected_ph": '',
                "preditected_ph": 'ف',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'normal',
                "speech_error_type": 'replace',
                "uthmani_pos": (0, 2),
                "ph_pos": (0, 2),
                "expected_ph": 'قَ',
                "preditected_ph": 'ك',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 4),
                "expected_ph": 'اا',
                "preditected_ph": 'ۥۥ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['NORMAL_MADD'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'delete',
                "uthmani_pos": (3, 5),
                "ph_pos": (4, 6),
                "expected_ph": 'لُ',
                "preditected_ph": 'ل',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='madd-tabdeel-tashkeel-split',
    ),

    # ٱلْحَقُّ
    pytest.param(
        'ٱلْحَقُّ',
        'ءَلحَقق',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (5, 7),
                "ph_pos": (5, 8),
                "expected_ph": 'ققڇ',
                "preditected_ph": 'قق',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['QALQALAH'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": ['QALQALAH'],
            },
        ],
        id='haqq-1',
    ),

    # ٱلْحَقُّ متغير
    pytest.param(
        'ٱلْحَقُّ',
        'ءَلحقق',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'delete',
                "uthmani_pos": (3, 5),
                "ph_pos": (3, 5),
                "expected_ph": 'حَ',
                "preditected_ph": 'ح',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (5, 7),
                "ph_pos": (5, 8),
                "expected_ph": 'ققڇ',
                "preditected_ph": 'قق',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['QALQALAH'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": ['QALQALAH'],
            },
        ],
        id='haqq-2',
    ),

    # ٱلْحَقُّ متغير بالضمة
    pytest.param(
        'ٱلْحَقُّ',
        'ءَلحُقق',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'replace',
                "uthmani_pos": (3, 5),
                "ph_pos": (3, 5),
                "expected_ph": 'حَ',
                "preditected_ph": 'حُ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (5, 7),
                "ph_pos": (5, 8),
                "expected_ph": 'ققڇ',
                "preditected_ph": 'قق',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['QALQALAH'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": ['QALQALAH'],
            },
        ],
        id='haqq-3',
    ),

    # الٓمٓ
    pytest.param(
        'الٓمٓ',
        'ءَلِف لَااااااممممِۦۦۦۦۦۦم',
        False,  # meem_mokhfah
        [],
        id='alem-long',
    ),

    # الٓمٓ متغير
    pytest.param(
        'الٓمٓ',
        'ءَلِف لَاااااممممِۦۦۦۦۦۦم',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (1, 2),
                "ph_pos": (7, 13),
                "expected_ph": 'اااااا',
                "preditected_ph": 'ااااا',
                "expected_len": 6,
                "predicted_len": 5,
                "ref_rules": ['LAZIM_MADD'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='alem-short',
    ),

    # لَكَ
    pytest.param(
        'لَكَ',
        'لَكَا',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'insert',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 3),
                "expected_ph": 'ك',
                "preditected_ph": 'كَ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'normal',
                "speech_error_type": 'insert',
                "uthmani_pos": (4, 4),
                "ph_pos": (3, 3),
                "expected_ph": '',
                "preditected_ph": 'ا',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": [],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='laka-madd',
    ),

    # إظهار بدل من الإدغام في أحكام النون الساكنة
    pytest.param(
        'مَن يَعْمَلْ',
        'مَنيَعمَل',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (4, 6),
                "ph_pos": (2, 6),
                "expected_ph": 'يييَ',
                "preditected_ph": 'نيَ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IDGHAM_GONNAH_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['IZHAR_NOON'],
                "missing_rules": [],
            },
        ],
        id='idgham-izhar-noon',
    ),

    # نطق النون المقلبة نونا مظهرة
    pytest.param(
        'مِنۢ بَعْدِ',
        'مِنبَعدڇ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 5),
                "expected_ph": '۾۾۾',
                "preditected_ph": 'ن',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IQLAB_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['IZHAR_NOON'],
                "missing_rules": [],
            },
        ],
        id='iqlab-noon-izhar',
    ),

    # إنقاص مقدار غنة الإقلاب
    pytest.param(
        'مِنۢ بَعْدِ',
        'مِ۾بَعدڇ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 5),
                "expected_ph": '۾۾۾',
                "preditected_ph": '۾',
                "expected_len": 2,
                "predicted_len": 1.0,
                "ref_rules": ['IQLAB_NOON'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='iqlab-ghunnah-short',
    ),

    # نطق النون المخفاة نونا مظهرة
    pytest.param(
        'مِن قَبْلِكَ',
        'مِنقَبڇلِك',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 5),
                "expected_ph": 'ںںں',
                "preditected_ph": 'ن',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IKHFAA_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['IZHAR_NOON'],
                "missing_rules": [],
            },
        ],
        id='ikhfa-noon-izhar',
    ),

    # إنقاص مقدار الإخفاء
    pytest.param(
        'مِن قَبْلِكَ',
        'مِںںقَبڇلِك',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 5),
                "expected_ph": 'ںںں',
                "preditected_ph": 'ںں',
                "expected_len": 2,
                "predicted_len": 1.5,
                "ref_rules": ['IKHFAA_NOON'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='ikhfa-ghunnah-short',
    ),

    # نطق إظهار النون إخفاء
    pytest.param(
        'أَنْعَمْتَ',
        'ءَںںنعَمت',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 3),
                "expected_ph": 'ن',
                "preditected_ph": 'ںںن',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IZHAR_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['IKHFAA_NOON'],
                "missing_rules": [],
            },
        ],
        id='izhar-instead-of-ikhfa-noon',
    ),

    # نطق إظهار النون إخفاء متغير
    pytest.param(
        'أَنْعَمْتَ',
        'ءَںںعَمت',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 3),
                "expected_ph": 'ن',
                "preditected_ph": 'ںں',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IZHAR_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['IKHFAA_NOON'],
                "missing_rules": [],
            },
        ],
        id='izhar-instead-of-ikhfa',
    ),

    # مد النون المظهرة
    pytest.param(
        'أَنْعَمْتَ',
        'ءَننعَمت',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 3),
                "expected_ph": 'ن',
                "preditected_ph": 'نن',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IZHAR_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['MOSHADAD_NOON'],
                "missing_rules": [],
            },
        ],
        id='noon-madd',
    ),

    # نطق الميم المخفاة ميما مدغمة
    pytest.param(
        'تَرْمِيهِم بِحِجَارَةٍ',
        'تَرمِۦۦهِمممبِحِجَاارَه',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (9, 10),
                "ph_pos": (9, 12),
                "expected_ph": '۾۾۾',
                "preditected_ph": 'ممم',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IKHFAA_MEEM'],
                "inserted_rules": [],
                "replaced_rules": ['IDGHAM_MEEM'],
                "missing_rules": [],
            },
        ],
        id='meem-ikhfa-as-idgham',
    ),

    # نطق الميم المدغمة نونا
    pytest.param(
        'مِنۢ بَعْدِ',
        'مِمممبَعدڇ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 5),
                "expected_ph": '۾۾۾',
                "preditected_ph": 'ممم',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IQLAB_NOON'],
                "inserted_rules": [],
                "replaced_rules": ['IDGHAM_GONNAH_NOON'],
                "missing_rules": [],
            },
        ],
        id='meem-idgham-as-noon',
    ),

    # نطق الميم المخفاة ميما مخفاة (meem_mokhfah='meem')
    pytest.param(
        'تَرْمِيهِم بِحِجَارَةٍ',
        'تَرمِۦۦهِ۾۾۾بِحِجَاارَه',
        True,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (9, 10),
                "ph_pos": (9, 12),
                "expected_ph": 'ممم',
                "preditected_ph": '۾۾۾',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IKHFAA_MEEM'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='meem-mokhfah-as-meem',
    ),

    # الإقلاب مع meem_mokhfah='meem'
    pytest.param(
        'مِنۢ بَعْدِ',
        'مِ۾۾۾بَعدڇ',
        True,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 3),
                "ph_pos": (2, 5),
                "expected_ph": 'ممم',
                "preditected_ph": '۾۾۾',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IQLAB_NOON'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='meem-mokhfah-iqlab',
    ),

    # تكرار الحرف أكثر من اللازم
    pytest.param(
        'ٱلرَّحِيمِ',
        'ءَررررَحِۦۦۦۦم',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 5),
                "ph_pos": (2, 5),
                "expected_ph": 'ررَ',
                "preditected_ph": 'ررررَ',
                "expected_len": 2,
                "predicted_len": 4,
                "ref_rules": ['IDGHAM_KAMEL'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='harf-repeat',
    ),

    # إظهار الحرف المدغم
    pytest.param(
        'ٱلرَّحِيمِ',
        'ءَلرَحِۦۦۦۦم',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (2, 5),
                "ph_pos": (2, 5),
                "expected_ph": 'ررَ',
                "preditected_ph": 'لرَ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['IDGHAM_KAMEL'],
                "inserted_rules": [],
                "replaced_rules": ['IZHAR'],
                "missing_rules": [],
            },
        ],
        id='idgham-izhar-raa',
    ),

    # التكرار المبالغ فيه في الحرف المشدد
    pytest.param(
        'وَعَدَّدَهُۥ',
        'وَعَددددَدَه',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (4, 7),
                "ph_pos": (4, 7),
                "expected_ph": 'ددَ',
                "preditected_ph": 'ددددَ',
                "expected_len": 2,
                "predicted_len": 4,
                "ref_rules": ['TASHDEED'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='shadda-repeat',
    ),

    # الألفات السبعة
    pytest.param(
        'لَّٰكِنَّا۠ هُوَ',
        'لَااكِننننَااهُۥۥ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (12, 14),
                "ph_pos": (11, 13),
                "expected_ph": 'هُ',
                "preditected_ph": 'ااهُ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['SKOON_MOSTATEEL_MID_DELETE'],
                "inserted_rules": [],
                "replaced_rules": ['SKOON_MOSTATEEL_END_ADD'],
                "missing_rules": [],
            },
        ],
        id='sabaa-alifat',
    ),

    # كسر التنوين
    pytest.param(
        'أَحَدٌ ٱللَّهُ',
        'ءَحَدُنُللَااااه',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tashkeel',
                "speech_error_type": 'replace',
                "uthmani_pos": (5, 6),
                "ph_pos": (6, 8),
                "expected_ph": 'نِ',
                "preditected_ph": 'نُ',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['KASR_TANWEEN_ILTIQAA_SAKENAYN'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='tanween-kasr',
    ),

    # حذف الحرف الأول من الملتقيان الساكنان
    pytest.param(
        'وَقَالَا ٱلْحَمْدُ',
        'وَقَاالَااءَلحَمدڇ',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (10, 11),
                "ph_pos": (8, 9),
                "expected_ph": 'ل',
                "preditected_ph": 'ااءَل',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['DELETE_FIRST_ILTIQAA_SAKENAYN', 'HAMZAT_WASL_DELETE'],
                "inserted_rules": [],
                "replaced_rules": ['NORMAL_MADD'],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (10, 11),
                "ph_pos": (8, 9),
                "expected_ph": 'ل',
                "preditected_ph": 'ءَل',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['DELETE_FIRST_ILTIQAA_SAKENAYN', 'HAMZAT_WASL_DELETE'],
                "inserted_rules": ['HAMZAT_WASL_INSERT'],
                "replaced_rules": [],
                "missing_rules": [],
            },
        ],
        id='iltiqaa-sakenayn',
    ),

    # آخر مثال في tests/test_explain_error_api.py
    pytest.param(
        'فَمَنْ أَظْلَمُ مِمَّنِ ٱفْتَرَىٰ عَلَى ٱللَّهِ كَذِبًا أَوْ كَذَّبَ بِـَٔايَـٰتِهِۦٓ أُو۟لَـٰٓئِكَ يَنَالُهُمْ نَصِيبُهُم مِّنَ ٱلْكِتَـٰبِ',
        'فَمَنءَظلَمُمِممممَنِفتَرَااعَلَللَااهِكَذِبَنءَوكَذذَبَبِءَاايَااتِهِۦۦۦۦءُلَااءِكَيَنَاالُهُمنَصِۦۦبُهُممممِنَلكِتَاااب',
        False,  # meem_mokhfah
        [
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (93, 94),
                "ph_pos": (78, 82),
                "expected_ph": 'اااا',
                "preditected_ph": 'اا',
                "expected_len": 4,
                "predicted_len": 2,
                "ref_rules": ['MOTTASEL_MADD'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (137, 138),
                "ph_pos": (119, 123),
                "expected_ph": 'اااا',
                "preditected_ph": 'ااا',
                "expected_len": 4,
                "predicted_len": 3,
                "ref_rules": ['AARED_MADD'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": [],
            },
            {
                "error_type": 'tajweed',
                "speech_error_type": 'replace',
                "uthmani_pos": (138, 139),
                "ph_pos": (123, 125),
                "expected_ph": 'بڇ',
                "preditected_ph": 'ب',
                "expected_len": -1,
                "predicted_len": -1,
                "ref_rules": ['QALQALAH'],
                "inserted_rules": [],
                "replaced_rules": [],
                "missing_rules": ['QALQALAH'],
            },
        ],
        id='aya-7-37-last-api-case',
    ),

    # GROUND TRUTH END
]


@pytest.mark.parametrize(
    "uthmani_text,predicted_text,meem_mokhfah,expected",
    API_GROUND_TRUTH,
)
def test_explain_error_api_ground_truth(
    uthmani_text,
    predicted_text,
    meem_mokhfah,
    expected,
    moshaf,
    moshaf_meem,
):
    moshaf_ = moshaf_meem if meem_mokhfah else moshaf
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
    assert [_error_signature(err) for err in errors] == expected
