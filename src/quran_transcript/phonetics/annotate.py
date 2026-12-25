from dataclasses import dataclass

from ..alphabet import phonetics as ph
from .tajweed_rulses import CorrectnessType, TajweedRuleType
from .tajweed_rulses import TajweedRuleType as tp


@dataclass(frozen=True)
class PossilbleTajweedRuleMistake:
    tp: TajweedRuleType
    correctness: CorrectnessType
    reps: list[TajweedRuleType | str]


_taj_to_possilble_mistaks: list[PossilbleTajweedRuleMistake] = [
    # المدود
    PossilbleTajweedRuleMistake(
        tp=tp.NORMAL_MADD,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.LAZIM_MADD,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.ELEWAD_MADD,
        correctness="count",
        reps=[
            "",  # delete entrily
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.MONFASEL_MADD,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.MOTTASEL_MADD,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.LEEN_MADD,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.AARED_MADD,
        correctness="count",
        reps=[],
    ),
    # السكون الستدير
    PossilbleTajweedRuleMistake(
        tp=tp.SKOON_MOSTADEER_DELETE,
        correctness="match",
        reps=[
            tp.NORMAL_MADD,
            f"{ph.hamza}{ph.fatha}",
            f"{ph.hamza}{ph.dama}",
            f"{ph.hamza}{ph.kasra}",
        ],
    ),
    # السكون المستطيل
    PossilbleTajweedRuleMistake(
        tp=tp.SKOON_MOSTATEEL_MID_DELETE,
        correctness="match",
        reps=[
            tp.NORMAL_MADD,
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.SKOON_MOSTATEEL_END_ADD,
        correctness="match",
        reps=[
            tp.SKOON_MOSTATEEL_MID_DELETE,
        ],
    ),
    # حذف توني هاء التأنيث وقفا
    PossilbleTajweedRuleMistake(
        tp=tp.TANWEEN_FATAH_FOR_HAA_TANEETH_PAUSE,
        correctness="match",
        reps=[
            tp.ELEWAD_MADD,
        ],
    ),
    # ألف مد العوض وسطا
    PossilbleTajweedRuleMistake(
        tp=tp.TANWEEN_FATH_ALIF_MID_DELETE,
        correctness="match",
        reps=[
            tp.NORMAL_MADD,
        ],
    ),
    # احكام النون الساكنة والتنوين
    PossilbleTajweedRuleMistake(
        tp=tp.IZHAR_NOON,
        correctness="match",
        reps=[
            tp.IDGHAM_GONNAH_NOON,
            tp.IKHFAA_NOON,
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.IDGHAM_GONNAH_NOON,
        correctness="count",
        reps=[
            tp.IZHAR_NOON,
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.IQLAB_NOON,
        correctness="count",
        reps=[
            tp.IDGHAM_GONNAH_NOON,
            tp.IZHAR_NOON,
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.IKHFAA_NOON,
        correctness="count",
        reps=[
            tp.IZHAR_NOON,
        ],
    ),
    # الميم الساكنة
    PossilbleTajweedRuleMistake(
        tp=tp.IZHAR_MEEM,
        correctness="count",
        reps=[
            tp.IKHFAA_MEEM,
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.IDGHAM_MEEM,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.IKHFAA_MEEM,
        correctness="count",
        reps=[
            tp.IZHAR_MEEM,
            f"{ph.meem}",  # this can be up to a count
            f"{ph.meem_mokhfah}",  # this can be up to a count
        ],
    ),
    # النون والميم المشدتين
    PossilbleTajweedRuleMistake(
        tp=tp.MOSHADAD_NOON,
        correctness="count",
        reps=[],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.MOSHADAD_MEEM,
        correctness="count",
        reps=[],
    ),
    # الإدغام
    PossilbleTajweedRuleMistake(
        tp=tp.IDGHAM_KAMEL,
        correctness="count",
        reps=[
            tp.IZHAR,
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.IDGHAM_NAQIS,
        correctness="match",
        reps=[
            tp.IDGHAM_KAMEL,
            "first",  #  the first letter mosshaddd
        ],
    ),
    # التشديد
    PossilbleTajweedRuleMistake(
        tp=tp.TASHDEED,
        correctness="count",
        reps=[],
    ),
    # كسر التنوين لالتقاء الساكنين
    PossilbleTajweedRuleMistake(
        tp=tp.KASR_TANWEEN_ILTIQAA_SAKENAYN,
        correctness="match",
        reps=[
            "",  # delete tanwen
            ph.fatha,  # tashkeel
            ph.dama,  # tashkeel
        ],
    ),
    # حضف الأول لالتقاء الساكنين
    PossilbleTajweedRuleMistake(
        tp=tp.DELETE_FIRST_ILTIQAA_SAKENAYN,
        correctness="match",
        reps=[tp.NORMAL_MADD],
    ),
    # التسهيل
    PossilbleTajweedRuleMistake(
        tp=tp.TASHEEL,
        correctness="match",
        reps=[ph.hamza, ph.haa],
    ),
    # القلقة
    PossilbleTajweedRuleMistake(
        tp=tp.QALQALAH,
        correctness="match",
        reps=[ph.fatha, ph.dama, ph.kasra],
    ),
    # همزة الوصل
    PossilbleTajweedRuleMistake(
        tp=tp.HAMZAT_WASL_DELETE,
        correctness="match",
        reps=[
            f"{ph.hamza}{ph.fatha}",
            f"{ph.hamza}{ph.dama}",
            f"{ph.hamza}{ph.kasra}",
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.KASR_NOUNS_HAMZAT_WASL,
        correctness="match",
        reps=[ph.fatha, ph.dama],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.KASR_VERB_HAMZAT_WASL,
        correctness="match",
        reps=[ph.fatha, ph.dama],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.DAM_VERB_HAMZAT_WASL,
        correctness="match",
        reps=[ph.fatha, ph.kasra],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.FATH_ALL_HAMZAT_WASL,
        correctness="match",
        reps=[ph.dama, ph.kasra],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.ILTIQAA_HAMZATAN_SECOND_MADD_WAW,
        correctness="match",
        reps=[
            f"{ph.hamza}",
            f"{ph.yaa_madd}",
        ],
    ),
    PossilbleTajweedRuleMistake(
        tp=tp.ILTIQAA_HAMZATAN_SECOND_MADD_YAA,
        correctness="match",
        reps=[
            f"{ph.hamza}",
            f"{ph.waw_madd}",
        ],
    ),
]
