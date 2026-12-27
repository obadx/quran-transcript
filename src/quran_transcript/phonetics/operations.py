import re
from dataclasses import dataclass, field

from ..alphabet import phonetics as ph
from ..alphabet import uthmani as uth
from .conv_base_operation import (
    ConversionOperation,
    PhonetizerMappings,
    QuranREWithMapping,
    init_mappings,
)
from .moshaf_attributes import MoshafAttributes, get_moshaf_literal_values
from .tajweed_rulses import (
    TajweedRuleType,
)


@dataclass
class DisassembleHrofMoqatta(ConversionOperation):
    arabic_name: str = "فك الحروف المقطعة"
    regs: list[QuranREWithMapping] = field(default_factory=list)

    def __post_init__(self):
        super().__post_init__()
        for word, rep in uth.hrof_moqtaa_disassemble.items():
            self.regs.append(QuranREWithMapping(word, rep, None))


@dataclass(frozen=True)
class SpecialCaseQuranRE:
    reg: QuranREWithMapping | None
    attr_to_reg: dict[str, QuranREWithMapping] | None


@dataclass
class SpecialCases(ConversionOperation):
    arabic_name: str = "فك الحالات الخاصة"
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [DisassembleHrofMoqatta()]
    )
    regs: list[QuranREWithMapping] = field(default_factory=list)

    def __post_init__(self):
        super().__post_init__()
        self.special_regs: list[SpecialCaseQuranRE] = []
        for case in uth.special_patterns:
            pattern = case.pattern
            if case.pos == "start":
                pattern = r"M:^" + pattern[2:]
            elif case.pos == "end":
                pattern = pattern + r"$"

            if case.attr_name is not None:
                assert case.opts is not None
                d = {}
                for moshaf_attr, rep_pattern in case.opts.items():
                    d[moshaf_attr] = QuranREWithMapping(pattern, rep_pattern, None)
                self.special_regs.append(SpecialCaseQuranRE(reg=None, attr_to_reg=d))
            elif case.target_pattern is not None:
                self.special_regs.append(
                    SpecialCaseQuranRE(
                        reg=QuranREWithMapping(pattern, case.target_pattern, None),
                        attr_to_reg=None,
                    )
                )
            else:
                raise ValueError()

    def forward(
        self,
        text: str,
        moshaf: MoshafAttributes,
        mappings: PhonetizerMappings,
        sura_idx: int = 0,
    ) -> tuple[str, PhonetizerMappings]:
        for case, special_reg in zip(uth.special_patterns, self.special_regs):
            if case.sura_idx in {0, sura_idx}:
                if case.attr_name is not None:
                    assert special_reg.attr_to_reg is not None
                    moshaf_attr = getattr(moshaf, case.attr_name)
                    reg = special_reg.attr_to_reg[moshaf_attr]
                elif case.target_pattern is not None:
                    assert special_reg.reg is not None
                    reg = special_reg.reg
                else:
                    raise ValueError()

                text, mappings = reg.sub(text, mappings)

        return text, mappings


@dataclass
class BeginWithHamzatWasl(ConversionOperation):
    arabic_name: str = (
        "تحويل همزة الوصل في البداية لهمة في الأسماء والأفعلا والمعرف بأل"
    )
    regs: list[QuranREWithMapping] = field(default_factory=list)
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            DisassembleHrofMoqatta(),
            SpecialCases(),
        ]
    )

    def __post_init__(self):
        super().__post_init__()
        letters = f"{uth.pure_letters_group}{uth.hamazat_group}"
        self.third_letter_haraka_regs = re.compile(
            f"^{uth.hamzat_wasl}(?:{uth.noon}[{uth.noon_ikhfaa_group}]|[{letters}]{uth.shadda}|(?:{uth.noon}{uth.meem_iqlab}|[{letters}][{uth.harakat_group}{uth.ras_haaa}])[{letters}])(.)"
        )

        self.has_hmzat_wasl_regs = re.compile(f"^{uth.hamzat_wasl}")

        # الأسماء
        self.asmaa_quran_re = QuranREWithMapping(
            f"M:<T:^{uth.hamzat_wasl}>",
            f"<T:{uth.hamza}{uth.kasra}>",
            TajweedRuleType.KASR_NOUNS_HAMZAT_WASL,
        )

        # الافعال
        self.verbs_quran_re = {
            third_haraka: QuranREWithMapping(
                f"M:<T:^{uth.hamzat_wasl}>",
                f"<T:{uth.hamza}{third_haraka}>",
                rule,
            )
            for third_haraka, rule in zip(
                [uth.kasra, uth.dama],
                [
                    TajweedRuleType.KASR_VERB_HAMZAT_WASL,
                    TajweedRuleType.DAM_VERB_HAMZAT_WASL,
                ],
            )
        }

        # التقاء همزنات ففي فعل
        haraka_to_letter_madd = {
            uth.kasra: uth.yaa,
            uth.dama: uth.waw,
        }
        self.verb_two_hamza_quran_re = {
            third_haraka: QuranREWithMapping(
                f"M:<D0:(^{uth.hamza}.)><T:[{uth.hamazat_group}]><D1:{uth.ras_haaa}>",
                f"<D0:\\1><T:{haraka_to_letter_madd[third_haraka]}>",
                rule,
            )
            for third_haraka, rule in zip(
                [uth.kasra, uth.dama],
                [
                    TajweedRuleType.ILTIQAA_HAMZATAN_SECOND_MADD_YAA,
                    TajweedRuleType.ILTIQAA_HAMZATAN_SECOND_MADD_WAW,
                ],
            )
        }

        # المعرف بال
        self.with_all_quran_re = QuranREWithMapping(
            f"M:<T:^{uth.hamzat_wasl}>",
            f"<T:{uth.hamza}{uth.fatha}>",
            TajweedRuleType.FATH_ALL_HAMZAT_WASL,
        )

    def _get_verb_third_letter_haraka(self, verb: str):
        if verb in uth.begin_hamzat_wasl.damma_aarida_verbs:
            return uth.kasra

        match = self.third_letter_haraka_regs.search(verb)
        if match:
            haraka = match.group(1)
            if haraka == uth.dama:
                return uth.dama
            elif haraka in {uth.kasra, uth.fatha}:
                return uth.kasra
            else:
                raise ValueError(
                    f"Can no determine haraka exeptected: ضمة أو فتحة أو كسرة got : `{haraka}`"
                )

        raise ValueError("Can not found match to extract harak")

    def forward(
        self,
        text: str,
        moshaf: MoshafAttributes,
        mappings: PhonetizerMappings,
        sura_idx: int = 0,
    ) -> tuple[str, PhonetizerMappings]:
        new_text = text
        if self.has_hmzat_wasl_regs.search(text):
            words = text.split(uth.space)
            first_word = words[0]
            # الأسماء
            if (first_word in uth.begin_hamzat_wasl.verbs_nouns_inter) or (
                first_word in uth.begin_hamzat_wasl.nouns
            ):
                new_text, mappings = self.asmaa_quran_re.sub(
                    new_text,
                    mappings,
                )
            # الأفعال
            elif first_word in uth.begin_hamzat_wasl.verbs:
                third_letter_haraka = self._get_verb_third_letter_haraka(first_word)

                new_text, mappings = self.verbs_quran_re[third_letter_haraka].sub(
                    new_text,
                    mappings,
                )

                # اجتماع همزتان
                new_text, mappings = self.verb_two_hamza_quran_re[
                    third_letter_haraka
                ].sub(
                    new_text,
                    mappings,
                )

            # المعرف بأل
            else:
                new_text, mappings = self.with_all_quran_re.sub(
                    new_text,
                    mappings,
                )

        return new_text, mappings


@dataclass
class BeginWithSaken(ConversionOperation):
    arabic_name: str = "البدأ بحرف ساكن"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<r:(^.){uth.ras_haaa}>",
                f"<r:\\1{uth.kasra}>",
                None,
            ),
        ]
    )


@dataclass
class ConvertAlifMaksora(ConversionOperation):
    arabic_name: str = "تحويل الأف المقصورة إله: حضف أو ألف أو ياء"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # حذف الأف المقصورة من الاسم المقصور النكرة
            QuranREWithMapping(
                f"M:<r:({uth.tanween_fath_modgham}|{uth.tanween_fath_iqlab}|{uth.tanween_fath_mothhar})>{uth.alif_maksora}",
                r"<r:\1>",
                None,
            ),
            # تحويلا الألف المقصورة المحضوفة وصلا إلى ألف
            QuranREWithMapping(
                f"M:<T:({uth.fatha}){uth.alif_maksora}><D0:({uth.space}|$)>",
                f"<T:\\1{uth.alif}><D0:\\2>",
                None,
            ),
            # تحويل الألف الخنرجية في السم المقصور لألف
            QuranREWithMapping(
                f"M:<x:{uth.alif_maksora}><y:{uth.alif_khnjaria}>",
                f"<y:{uth.alif}>",
                None,
            ),
            # تحويلا الألف المقصورة المسبوقة بكسرة إلي ياء
            QuranREWithMapping(
                f"M:<T:{uth.kasra}{uth.alif_maksora}>",
                f"<T:{uth.kasra}{uth.yaa}>",
                None,
            ),
            # ياء
            QuranREWithMapping(
                f"M:<T:{uth.alif_maksora}><D0:([{uth.harakat_group}{uth.ras_haaa}{uth.shadda}{uth.tanween_dam}{uth.madd}])>",
                f"<T:{uth.yaa}><D0:\\1>",
                None,
            ),
        ]
    )


@dataclass
class DeleteShaddaAtBeginning(ConversionOperation):
    arabic_name: str = "حذف الشدة من الحرف الأول"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<T:(^.)>{uth.shadda}",
                r"<T:\1>",
                None,
            ),
        ]
    )


@dataclass
class NormalizeHmazat(ConversionOperation):
    arabic_name: str = "توحيد الهمزات"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<T:[{uth.hamazat_group}]>",
                f"<T:{uth.hamza}>",
                None,
            ),
        ]
    )


@dataclass
class IthbatYaaYohie(ConversionOperation):
    arabic_name: str = "إثبات الياء في أفعال المضارعة: نحي"
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [ConvertAlifMaksora(), NormalizeHmazat()]
    )
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<x:([{uth.hamza}{uth.noon}{uth.yaa}{uth.taa_mabsoota}]{uth.dama}{uth.haa_mohmala}{uth.ras_haaa}{uth.yaa})><y:{uth.kasra}><z:({uth.space}|$)>",
                f"<x:\\1><y:{uth.kasra}{uth.yaa}><z:\\2>",
                None,
            ),
        ]
    )


@dataclass
class RemoveKasheeda(ConversionOperation):
    arabic_name: str = "حذف الكشيدة"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:{uth.kasheeda}",
                "",
                None,
            ),
        ]
    )


@dataclass
class RemoveHmzatWaslMiddle(ConversionOperation):
    arabic_name: str = "حذف همزة الوصل وصلا"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<D0:([^^])><T:{uth.hamzat_wasl}>",
                r"<D0:\1>",
                TajweedRuleType.HAMZAT_WASL_DELETE,
            ),
        ]
    )


@dataclass
class RemoveSkoonMostadeer(ConversionOperation):
    arabic_name: str = "حذف الحرف أعلاه سكون مستدير"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<T:.{uth.skoon_mostadeer}>",
                r"",
                TajweedRuleType.SKOON_MOSTADEER_DELETE,
            ),
        ]
    )


@dataclass
class SkoonMostateel(ConversionOperation):
    arabic_name: str = "ضبط السكون المستطيل"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # remove from the middle
            QuranREWithMapping(
                f"M:<T:{uth.alif}{uth.skoon_mostateel}><r:{uth.space}>",
                f"<r:{uth.space}>",
                TajweedRuleType.SKOON_MOSTATEEL_MID_DELETE,
            ),
            # convert to alif at the end
            QuranREWithMapping(
                f"M:<T:{uth.alif}><D0:{uth.skoon_mostateel}$>",
                f"<T:{uth.alif}>",
                TajweedRuleType.SKOON_MOSTATEEL_END_ADD,
            ),
        ]
    )


@dataclass
class RemoveTanweenFatahAtEndFromTaaMarboota(ConversionOperation):
    arabic_name: str = "حذف التنوين بالفتح بعد هاء التأنيث وقفا"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<T:({uth.taa_marboota})><D0:{uth.tanween_fath}[{uth.meem_iqlab}{uth.tanween_idhaam_dterminer}]?$>",
                r"<T:\1>",
                TajweedRuleType.TANWEEN_FATAH_FOR_HAA_TANEETH_PAUSE,
            ),
        ]
    )


@dataclass
class MaddAlewad(ConversionOperation):
    arabic_name: str = "ضبط مد العوض وسطا ووقفا"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # remove from the middle
            QuranREWithMapping(
                f"M:<r0:({uth.tanween_fath_modgham}|{uth.tanween_fath_iqlab}|{uth.tanween_fath_mothhar})><T:{uth.alif}><r1:({uth.space})>",
                r"<r0:\1><r1:\2>",
                TajweedRuleType.TANWEEN_FATH_ALIF_MID_DELETE,
            ),
            # convert to alif at the end
            QuranREWithMapping(
                f"M:<T:{uth.tanween_fath}>[{uth.meem_iqlab}{uth.tanween_idhaam_dterminer}]?<D0:({uth.alif}?$)>",
                f"<T:{uth.fatha}{uth.alif}>",
                TajweedRuleType.ELEWAD_MADD,
            ),
        ]
    )


@dataclass
class WawAlsalah(ConversionOperation):
    arabic_name: str = "إبدال واو الصلاة ومثيلاتها ألفا"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:{uth.waw}<x:{uth.alif_khnjaria}>",
                f"<x:{uth.alif}>",
                None,
            ),
        ]
    )


@dataclass
class EnlargeSmallLetters(ConversionOperation):
    arabic_name: str = (
        "تكبير الألف والياء والاو والنون الصغار مع حذف مد الصلة عند الوقف"
    )
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # small alif
            QuranREWithMapping(
                f"M:<x:{uth.alif_khnjaria}>",
                f"<x:{uth.alif}>",
                None,
            ),
            # small noon
            QuranREWithMapping(
                f"M:<x:{uth.small_noon}>",
                f"<x:{uth.noon}>",
                None,
            ),
            # small waw
            QuranREWithMapping(
                f"M:<x:({uth.haa}{uth.dama})>{uth.small_waw}{uth.madd}?<y:($)>",
                r"<x:\1><y:\2>",
                None,
            ),
            QuranREWithMapping(
                f"M:<x:{uth.small_waw}>",
                f"<x:{uth.waw}>",
                None,
            ),
            # Small yaa
            QuranREWithMapping(
                f"M:<x:{uth.small_yaa}>",
                f"<x:{uth.small_yaa_sila}>",
                None,
            ),
            QuranREWithMapping(
                f"M:<x:({uth.haa}{uth.kasra})>{uth.small_yaa_sila}{uth.madd}?<y:($)>",
                r"<x:\1><y:\2>",
                None,
            ),
            QuranREWithMapping(
                f"M:<x:{uth.small_yaa_sila}>",
                f"<x:{uth.yaa}>",
                None,
            ),
        ]
    )


@dataclass
class CleanEnd(ConversionOperation):
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            ConvertAlifMaksora(),
            NormalizeHmazat(),
            IthbatYaaYohie(),
            RemoveKasheeda(),
            RemoveSkoonMostadeer(),
            SkoonMostateel(),
            MaddAlewad(),
            WawAlsalah(),
            EnlargeSmallLetters(),
        ]
    )
    arabic_name: str = "تسكين حرف الوقف"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:({'|'.join([uth.fatha, uth.dama, uth.kasra, uth.tanween_dam_modgham, uth.tanween_dam_iqlab, uth.tanween_dam_mothhar, uth.tanween_kasr_modgham, uth.tanween_kasr_iqlab, uth.meem_iqlab, uth.tanween_idhaam_dterminer, uth.tanween_kasr_mothhar, uth.madd])})$",
                r"",
                None,
            ),
        ]
    )


@dataclass
class NormalizeTaa(ConversionOperation):
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            CleanEnd(),
        ]
    )
    arabic_name: str = "تحويب التاء المربطة في الوسط لتاء وفي الآخر لهاء"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<x:{uth.taa_marboota}>$",
                f"<x:{uth.haa}>",
                None,
            ),
            QuranREWithMapping(
                f"M:<x:{uth.taa_marboota}>",
                f"<x:{uth.taa_mabsoota}>",
                None,
            ),
        ]
    )


@dataclass
class AddAlifIsmAllah(ConversionOperation):
    arabic_name: str = "إضافة ألف مد الطبيعي في اسم الله عز وجل"
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            CleanEnd(),
            NormalizeTaa(),
        ]
    )
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                # لِّلَّهِ
                # with shadd at both lam
                f"M:<T:({uth.lam}(?:{uth.kasra}|{uth.shadda}{uth.kasra})?{uth.lam}{uth.shadda}{uth.fatha})><r1:({uth.haa}(?:$|.[^{uth.baa}{uth.waw}]))>",
                f"<T:\\1{uth.alif}><r1:\\2>",
                None,
            ),
        ]
    )


@dataclass
class PrepareGhonnaIdghamIqlab(ConversionOperation):
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            SpecialCases(),
            RemoveHmzatWaslMiddle(),
            CleanEnd(),
            NormalizeTaa(),
            AddAlifIsmAllah(),
        ]
    )
    arabic_name: str = "فك الإقلاب والعغنة الإدغام"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # الميم المدغمة
            QuranREWithMapping(
                f"M:<D0:{uth.meem}>{uth.space}?<T:{uth.meem}{uth.shadda}>",
                None,
                TajweedRuleType.IDGHAM_MEEM,
            ),
            # الميم المظهرة
            QuranREWithMapping(
                f"M:<T:{uth.meem}{uth.ras_haaa}>{uth.space}?<D0:.>",
                None,
                TajweedRuleType.IZHAR_MEEM,
            ),
            # الميم المخفاة
            QuranREWithMapping(
                f"M:<T:{uth.meem}>{uth.space}?<D0:{uth.baa}>",
                None,
                TajweedRuleType.IKHFAA_MEEM,
            ),
            # ----------------------------------------------------
            # النون المقلبة ميمام
            QuranREWithMapping(
                f"M:<T:{uth.noon}>[{uth.meem_iqlab}{uth.tanween_idhaam_dterminer}]<r:({uth.space}?)><D0:{uth.baa}>",
                f"<T:{uth.meem}><r:\\1><D0:{uth.baa}>",
                TajweedRuleType.IQLAB_NOON,
            ),
            # تنوين الفتح المقبل ميمام
            QuranREWithMapping(
                f"M:<D0:{uth.tanween_fath}><T:.><r:({uth.space})><D1:({uth.baa})>",
                f"<D0:{uth.fatha}><T:{uth.meem}><r:\\1><D1:\\2>",
                TajweedRuleType.IQLAB_NOON,
            ),
            #  فك تنوين الضم المقلب
            QuranREWithMapping(
                f"M:<D0:{uth.tanween_dam}><T:.><r:({uth.space})><D1:({uth.baa})>",
                f"<D0:{uth.dama}><T:{uth.meem}><r:\\1><D1:\\2>",
                TajweedRuleType.IQLAB_NOON,
            ),
            #  فك تنوين الكسر المقلب ميما
            QuranREWithMapping(
                f"M:<D0:{uth.tanween_kasr}><T:.><r:({uth.space})><D1:({uth.baa})>",
                f"<D0:{uth.kasra}><T:{uth.meem}><r:\\1><D1:\\2>",
                TajweedRuleType.IQLAB_NOON,
            ),
            # ----------------------------------------------------
            # فك التنوين المدغم
            QuranREWithMapping(
                f"M:<D0:{uth.tanween_fath}><T:.><D1:({uth.space}[{uth.noon_ikhfaa_group}{uth.noon_idgham_group}])>",
                f"<D0:{uth.fatha}><T:{uth.noon}><D1:\\1>",
                None,
            ),
            QuranREWithMapping(
                f"M:<D0:{uth.tanween_dam}><T:.><D1:({uth.space}[{uth.noon_ikhfaa_group}{uth.noon_idgham_group}])>",
                f"<D0:{uth.dama}><T:{uth.noon}><D1:\\1>",
                None,
            ),
            QuranREWithMapping(
                f"M:<D0:{uth.tanween_kasr}><T:.><D1:({uth.space}[{uth.noon_ikhfaa_group}{uth.noon_idgham_group}])>",
                f"<D0:{uth.kasra}><T:{uth.noon}><D1:\\1>",
                None,
            ),
            # ----------------------------------------------------
            # فك التنوين المظهر
            QuranREWithMapping(
                f"M:<T:{uth.tanween_fath_mothhar}>",
                f"<T:{uth.fatha}{uth.noon}{uth.ras_haaa}>",
                None,
            ),
            QuranREWithMapping(
                f"M:<T:{uth.tanween_dam_mothhar}>",
                f"<T:{uth.dama}{uth.noon}{uth.ras_haaa}>",
                None,
            ),
            QuranREWithMapping(
                f"M:<T:{uth.tanween_kasr_mothhar}>",
                f"<T:{uth.kasra}{uth.noon}{uth.ras_haaa}>",
                None,
            ),
            # ----------------------------------------------------
            # التنوين التنوين المدغمة
            QuranREWithMapping(
                f"M:<D0:{uth.noon}>{uth.space}<T:[{uth.yaa}{uth.noon}{uth.meem}{uth.waw}]>",
                None,
                TajweedRuleType.IDGHAM_GONNAH_NOON,
            ),
            # النون المخفاة
            QuranREWithMapping(
                f"M:<T:{uth.noon}>{uth.space}?<D0:[{uth.noon_ikhfaa_group}]>",
                None,
                TajweedRuleType.IKHFAA_NOON,
            ),
            # ----------------------------------------------------
            # النون المشددة
            QuranREWithMapping(
                f"M:[^{uth.space}{uth.noon}]<T:{uth.noon}{uth.shadda}>",
                None,
                TajweedRuleType.MOSHADAD_NOON,
            ),
            # ----------------------------------------------------
            # الميم المشددة
            QuranREWithMapping(
                f"M:[^{uth.space}{uth.noon}{uth.meem}]<T:{uth.meem}{uth.shadda}>",
                None,
                TajweedRuleType.MOSHADAD_MEEM,
            ),
            # ----------------------------------------------------
            # حذف الحرف الأول من الحفران المدغمان
            QuranREWithMapping(
                f"M:<D0:[{uth.pure_letters_without_yaa_and_waw_group}]>{uth.space}?<T:([{uth.pure_letters_group}]{uth.shadda})>",
                r"<T:\1>",
                TajweedRuleType.IDGHAM_KAMEL,
                insert_taj_cond=lambda rules, _: all(
                    r not in rules
                    for r in (
                        TajweedRuleType.IDGHAM_GONNAH_NOON,
                        TajweedRuleType.IDGHAM_MEEM,
                    )
                ),
            ),
            QuranREWithMapping(
                f"M:<r:([{uth.fatha}{uth.dama}])><D0:{uth.yaa}>{uth.space}?<T:([{uth.pure_letters_group}]{uth.shadda})>",
                r"<r:\1><T:\2>",
                TajweedRuleType.IDGHAM_KAMEL,
                insert_taj_cond=lambda rules, _: all(
                    r not in rules
                    for r in (
                        TajweedRuleType.IDGHAM_GONNAH_NOON,
                        TajweedRuleType.IDGHAM_MEEM,
                    )
                ),
            ),
            QuranREWithMapping(
                f"M:<r:([{uth.fatha}{uth.kasra}])><D0:{uth.waw}>{uth.space}?<T:([{uth.pure_letters_group}]{uth.shadda})>",
                r"<r:\1><T:\2>",
                TajweedRuleType.IDGHAM_KAMEL,
                insert_taj_cond=lambda rules, _: all(
                    r not in rules
                    for r in (
                        TajweedRuleType.IDGHAM_GONNAH_NOON,
                        TajweedRuleType.IDGHAM_MEEM,
                    )
                ),
            ),
            # QuranREWithMapping(
            #     f"M:<T:(?:([{uth.fatha}{uth.dama}]){uth.yaa}|([{uth.fatha}{uth.kasra}]){uth.waw}|[{uth.pure_letters_without_yaa_and_waw_group}])>{uth.space}?<D0:([{uth.pure_letters_group}]{uth.shadda})>",
            #     r"<T:\1\2><D0:\3>",
            #     # IdghamKamel(),
            #     None,
            # ),
            # ----------------------------------------------------
            # النون  والتنوين المظهرة
            # excluding كسر  التنوين
            QuranREWithMapping(
                f"M:<T:{uth.noon}{uth.ras_haaa}><D0:[^{uth.space}]>",
                None,
                TajweedRuleType.IZHAR_NOON,
            ),
            QuranREWithMapping(
                f"M:<T:{uth.noon}{uth.ras_haaa}>{uth.space}<D0:.[^{uth.ras_haaa}{uth.shadda}{uth.pure_letters_without_yaa_and_waw_group}]>",
                None,
                TajweedRuleType.IZHAR_NOON,
            ),
            # ----------------------------------------------------
            # الإدغام الناقص
            # يقع في كلمة واحدة لاستثناء إدفام النون والياء بغنة
            # TODO: we have to specific abouth what letters should be with idgham naqis
            QuranREWithMapping(
                f"M:<T:[{uth.pure_letters_without_yaa_and_waw_group}]><D0:[{uth.pure_letters_without_yaa_and_waw_group}]([{uth.harakat_group}]|$)>",
                None,
                TajweedRuleType.IDGHAM_NAQIS,
                insert_taj_cond=lambda rules, _: all(
                    r not in rules
                    for r in (
                        TajweedRuleType.IQLAB_NOON,
                        TajweedRuleType.IKHFAA_NOON,
                    )
                ),
            ),
        ]
    )


@dataclass
class IltiqaaAlsaknan(ConversionOperation):
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            PrepareGhonnaIdghamIqlab(),
        ]
    )
    arabic_name: str = "التقاء الساكنان وكسر التنوين"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # كسر التنوين
            QuranREWithMapping(
                f"M:<T:({uth.noon})><D0:{uth.ras_haaa}><D1:({uth.space}.[{uth.ras_haaa}{uth.shadda}{uth.pure_letters_without_yaa_and_waw_group}])>",
                f"<T:\\1{uth.kasra}><D1:\\2>",
                TajweedRuleType.KASR_TANWEEN_ILTIQAA_SAKENAYN,
            ),
            # حذف حرف المد الأول لاتقاء الساعكنان
            # alif
            QuranREWithMapping(
                f"M:<D0:({uth.fatha})><T:{uth.alif}><D1:({uth.space}.[{uth.ras_haaa}{uth.shadda}{uth.pure_letters_without_yaa_and_waw_group}])>",
                r"<D0:\1><D1:\2>",
                TajweedRuleType.DELETE_FIRST_ILTIQAA_SAKENAYN,
            ),
            # waw
            QuranREWithMapping(
                f"M:<D0:({uth.dama})><T:{uth.waw}><D1:({uth.space}.[{uth.ras_haaa}{uth.shadda}{uth.pure_letters_without_yaa_and_waw_group}])>",
                r"<D0:\1><D1:\2>",
                TajweedRuleType.DELETE_FIRST_ILTIQAA_SAKENAYN,
            ),
            # yaa
            QuranREWithMapping(
                f"M:<D0:({uth.kasra})><T:{uth.yaa}><D1:({uth.space}.[{uth.ras_haaa}{uth.shadda}{uth.pure_letters_without_yaa_and_waw_group}])>",
                r"<D0:\1><D1:\2>",
                TajweedRuleType.DELETE_FIRST_ILTIQAA_SAKENAYN,
            ),
        ]
    )


@dataclass
class Ghonna(ConversionOperation):
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            IltiqaaAlsaknan(),
            DeleteShaddaAtBeginning(),
        ]
    )
    arabic_name: str = "وضع الغنة في النون الميم"
    regs: list[QuranREWithMapping] = field(default_factory=list)
    ghonna_len: int = 3
    idgham_yaa_waw_len: int = 2

    def __post_init__(self):
        super().__post_init__()

        # الميم المخفار
        meem_mokhfah_reps = {
            "meem": ph.meem,
            "ikhfaa": ph.meem_mokhfah,
        }
        self.meem_mokhfah_regs: dict[str, QuranREWithMapping] = {
            mode: QuranREWithMapping(
                f"M:<T:{uth.meem}>{uth.space}?<D0:{uth.baa}>",
                f"<T:{meem_mokhfah_reps[mode] * self.ghonna_len}><D0:{uth.baa}>",
                None,
            )
            for mode in get_moshaf_literal_values("meem_mokhfah")
        }

        # إدغام النون في الياء و الواو
        self.idgham_yaa_waw_reg = QuranREWithMapping(
            f"M:{uth.noon}{uth.space}<T:([{uth.yaa}{uth.waw}])>",
            r"<T:" + r"\1" * (self.idgham_yaa_waw_len + 1) + r">",
            None,
        )

        # إخفاء النون
        self.noon_ikhfaa_reg = QuranREWithMapping(
            f"M:<T:{uth.noon}>{uth.space}?<D0:([{uth.noon_ikhfaa_group}])>",
            f"<T:{ph.noon_mokhfah * self.ghonna_len}><D0:\\1>",
            None,
        )

        # النون والميم المشددتين
        # العنة المتطرفة
        self.moshadada_end_reg = QuranREWithMapping(
            f"M:<T:([{uth.meem}{uth.noon}])>{uth.shadda}$",
            r"<T:" + r"\1" * self.ghonna_len + r">",
            None,
        )
        self.moshadada_reg = QuranREWithMapping(
            f"M:<T:([{uth.meem}{uth.noon}])>{uth.shadda}",
            r"<T:" + r"\1" * (self.ghonna_len + 1) + r">",
            None,
        )

    def forward(
        self,
        text: str,
        moshaf: MoshafAttributes,
        mappings: PhonetizerMappings,
        sura_idx: int = 0,
    ) -> tuple[str, PhonetizerMappings]:
        # الميم المخفار
        text, mappings = self.meem_mokhfah_regs[moshaf.meem_mokhfah].sub(
            text,
            mappings,
        )

        # إدغام النون في الياء و الواو
        text, mappings = self.idgham_yaa_waw_reg.sub(text, mappings)

        # إخفاء النون
        text, mappings = self.noon_ikhfaa_reg.sub(text, mappings)

        # النون والميم المشددتين
        # العنة المتطرفة
        text, mappings = self.moshadada_end_reg.sub(text, mappings)
        text, mappings = self.moshadada_reg.sub(text, mappings)

        return text, mappings


@dataclass
class Tasheel(ConversionOperation):
    arabic_name: str = "إضافة علامة التسهيل"
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            SpecialCases(),
        ]
    )
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<T:{uth.alif}><D0:{uth.tasheel_sign}>",
                f"<T:{ph.hamza_mosahala}>",
                TajweedRuleType.TASHEEL,
            ),
        ]
    )


@dataclass
class Imala(ConversionOperation):
    arabic_name: str = "فك التسهيل"
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            ConvertAlifMaksora(),
            EnlargeSmallLetters(),
        ]
    )
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            QuranREWithMapping(
                f"M:<D0:{uth.imala_sign}><T:{uth.alif}>",
                f"<D0:{ph.fatha_momala}><T:{ph.alif_momala}{ph.alif_momala}>",
                TajweedRuleType.TASHEEL,
            ),
        ]
    )


@dataclass
class MaddPattern:
    pattern: str
    target: str
    madd: str
    name: str


@dataclass
class Madd(ConversionOperation):
    arabic_name: str = "فك المد"
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            Ghonna(),
            Tasheel(),
            Imala(),
        ]
    )
    regs: list[QuranREWithMapping] = field(default_factory=list)
    madd_map: dict = field(
        default_factory=lambda: {
            "fath": MaddPattern(
                pattern=f"<r:({uth.fatha})><T:{uth.alif}>",
                target=ph.alif,
                madd=uth.alif,
                name="alif",
            ),
            "dam": MaddPattern(
                pattern=f"<r:({uth.dama})><T:{uth.waw}>",
                target=ph.waw_madd,
                madd=uth.waw,
                name="waw",
            ),
            "kasr": MaddPattern(
                pattern=f"<r:({uth.kasra})><T:{uth.yaa}>",
                target=ph.yaa_madd,
                madd=uth.yaa,
                name="yaa",
            ),
        }
    )

    def __post_init__(self):
        super().__post_init__()

        monfasel_lengths = get_moshaf_literal_values("madd_monfasel_len")
        mottasel_lengths = get_moshaf_literal_values("madd_mottasel_len")
        aared_lengths = get_moshaf_literal_values("madd_aared_len")

        # المد المنفصل
        # ها ويا التنبيه
        # NOTE: Excluding هَاؤُمُ because it is مد متصل
        # NOTE: in our script when idgam happens we drop the space of نَمْلَةٌۭ يَـٰٓأَيُّهَا -> نَملَتُيييَااءَييُهَاا
        self.monfasel_tanbih_regs = {
            length: QuranREWithMapping(
                f"M:<r:((?:^|{uth.space}|(?:(?:^|{uth.space})[{uth.faa}{uth.waw}{uth.hamza}]{uth.fatha}))[{uth.yaa}{uth.haa}]{uth.fatha}|{uth.yaa}{{3}}{uth.fatha})><T:{uth.alif}>{uth.madd}<D0:({uth.hamza}.[^{uth.space}{uth.meem}])>",
                f"<r:\\1><T:{ph.alif * length}><D0:\\2>",
                TajweedRuleType.MONFASEL_MADD,
            )
            for length in monfasel_lengths
        }

        # normal monfasel
        self.monfasel_regs = {
            length: [
                QuranREWithMapping(
                    f"M:{madd_patt.pattern}{uth.madd}<D0:({uth.space}{uth.hamza})>",
                    f"<r:\\1><T:{length * madd_patt.target}><D0:\\2>",
                    TajweedRuleType.MONFASEL_MADD,
                )
                for madd_patt in self.madd_map.values()
            ]
            for length in monfasel_lengths
        }

        # المد المتصل وقفا
        # أقوى السببين
        mottasel_waqf_lengths = {
            max(mottasel_waqf_length, aared_length)
            for mottasel_waqf_length in get_moshaf_literal_values("madd_mottasel_waqf")
            for aared_length in aared_lengths
        }
        self.mottasel_waqf_regs = {
            length: [
                QuranREWithMapping(
                    f"M:{madd_patt.pattern}{uth.madd}<D0:({uth.hamza}$)>",
                    f"<r:\\1><T:{length * madd_patt.target}><D0:\\2>",
                    TajweedRuleType.MOTTASEL_PAUSE_MADD,
                )
                for madd_patt in self.madd_map.values()
            ]
            for length in mottasel_waqf_lengths
        }

        # المد المتصل
        self.mottasel_regs = {
            length: [
                QuranREWithMapping(
                    f"M:{madd_patt.pattern}{uth.madd}<D0:({uth.hamza})>",
                    f"<r:\\1><T:{length * madd_patt.target}><D0:\\2>",
                    TajweedRuleType.MOTTASEL_MADD,
                )
                for madd_patt in self.madd_map.values()
            ]
            for length in mottasel_lengths
        }

        # المد اللازم
        # أوجه العنين
        self.yaa_alayn_regs = {
            length: QuranREWithMapping(
                f"M:<r:({uth.fatha})><T:{uth.yaa}>{uth.madd}",
                f"<r:\\1><T:{(length - 1) * ph.yaa}>",
                TajweedRuleType.LEEN_MADD,
            )
            for length in get_moshaf_literal_values("madd_yaa_alayn_alharfy")
        }

        # ميم آل عمران
        self.meem_aal_imran_regs: dict[str, QuranREWithMapping] = {}
        for mode in get_moshaf_literal_values("meem_aal_imran"):
            if mode == "wasl_2":
                meema_len = 2
                meem_aal_imran_taj_rule = TajweedRuleType.NORMAL_MADD
            else:
                meema_len = 6
                meem_aal_imran_taj_rule = TajweedRuleType.LAZIM_MADD
            self.meem_aal_imran_regs[mode] = QuranREWithMapping(
                f"M:<r:({uth.meem}{uth.kasra})><T:{uth.yaa}>{uth.madd}<D0:({uth.meem}{uth.fatha})>",
                f"<r:\\1><T:{ph.yaa_madd * meema_len}><D0:\\2>",
                meem_aal_imran_taj_rule,
            )

        self.lazim_regs = [
            QuranREWithMapping(
                # we might have the case where in طس the input is طَا سِيٓن and noon has no skoon letter
                f"M:{madd_patt.pattern}{uth.madd}<D0:([^{uth.hamza}](?:{uth.shadda}|{uth.ras_haaa}|[{ph.noon}{ph.meem}{ph.noon_mokhfah}]{{2,3}}|$))>",
                f"<r:\\1><T:{6 * madd_patt.target}><D0:\\2>",
                TajweedRuleType.LAZIM_MADD,
            )
            for madd_patt in self.madd_map.values()
        ]

        # المد العارض للسكون
        self.aared_regs = {
            length: [
                QuranREWithMapping(
                    f"M:{madd_patt.pattern}<D0:([^{uth.shadda}](?:{uth.ras_haaa}$|$|{ph.sakt}))>",
                    f"<r:\\1><T:{length * madd_patt.target}><D0:\\2>",
                    TajweedRuleType.AARED_MADD,
                )
                for madd_patt in self.madd_map.values()
            ]
            for length in aared_lengths
        }

        # مد اللين
        self.leen_regs = {
            length: QuranREWithMapping(
                f"M:<D0:({uth.fatha})><T:([{uth.yaa}{uth.waw}])><D1:({uth.ras_haaa}[^{uth.shadda}]{uth.ras_haaa}?$)>",
                # NOTE: kept as concatenation (not an f-string) because a
                # backslash inside an f-string expression needs Python >= 3.12
                # while this package supports 3.10+.
                "<D0:\\1><T:" + (length - 1) * "\\2" + "><D1:\\3>",
                TajweedRuleType.LEEN_MADD,
            )
            for length in get_moshaf_literal_values("madd_alleen_len")
        }

        # المد الطبيعي
        self.normal_madd_regs = [
            QuranREWithMapping(
                f"M:{madd_patt.pattern}<r1:([^{madd_patt.madd}{uth.ras_haaa}{uth.shadda}{uth.harakat_group}]|$)>",
                f"<r:\\1><T:{2 * madd_patt.target}><r1:\\2>",
                TajweedRuleType.NORMAL_MADD,
            )
            for madd_patt in self.madd_map.values()
        ]

    def forward(
        self,
        text: str,
        moshaf: MoshafAttributes,
        mappings: PhonetizerMappings,
        sura_idx: int = 0,
    ) -> tuple[str, PhonetizerMappings]:
        # المد المنفصل
        # ها ويا التنبيه
        text, mappings = self.monfasel_tanbih_regs[moshaf.madd_monfasel_len].sub(
            text, mappings
        )
        # normal monfasel
        for reg in self.monfasel_regs[moshaf.madd_monfasel_len]:
            text, mappings = reg.sub(text, mappings)

        # المد المتصل وقفا
        # أقوى السببين
        for reg in self.mottasel_waqf_regs[
            max(moshaf.madd_mottasel_waqf, moshaf.madd_aared_len)
        ]:
            text, mappings = reg.sub(text, mappings)

        # المد المتصل
        for reg in self.mottasel_regs[moshaf.madd_mottasel_len]:
            text, mappings = reg.sub(text, mappings)

        # المد اللازم
        # أوجه العنين
        text, mappings = self.yaa_alayn_regs[moshaf.madd_yaa_alayn_alharfy].sub(
            text, mappings
        )

        # ميم آل عمران
        text, mappings = self.meem_aal_imran_regs[moshaf.meem_aal_imran].sub(
            text, mappings
        )

        for reg in self.lazim_regs:
            text, mappings = reg.sub(text, mappings)

        # المد العارض للسكون
        for reg in self.aared_regs[moshaf.madd_aared_len]:
            text, mappings = reg.sub(text, mappings)

        # مد اللين
        text, mappings = self.leen_regs[moshaf.madd_alleen_len].sub(text, mappings)

        # المد الطبيعي
        for reg in self.normal_madd_regs:
            text, mappings = reg.sub(text, mappings)

        return text, mappings


@dataclass
class Qalqla(ConversionOperation):
    arabic_name: str = "إضافة علامة القلقة"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # The qalqalah sign is mapped to the letter itself not to its shadda
            # or skoon
            # shadda at the end (the letter is doubled in `RemoveRasHaaAndShadda`)
            QuranREWithMapping(
                f"M:<T:([{uth.qlqla_group}])><D0:{uth.shadda}>$",
                f"<T:\\1{ph.qlqla}><D0:{uth.shadda}>",
                TajweedRuleType.QALQALAH,
            ),
            # skoon
            QuranREWithMapping(
                f"M:<T:([{uth.qlqla_group}])><D0:{uth.ras_haaa}>",
                f"<T:\\1{ph.qlqla}>",
                TajweedRuleType.QALQALAH,
            ),
            # the end without shadda
            QuranREWithMapping(
                f"M:<T:([{uth.qlqla_group}])>$",
                f"<T:\\1{ph.qlqla}>",
                TajweedRuleType.QALQALAH,
            ),
        ]
    )
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            CleanEnd(),
        ]
    )


@dataclass
class RemoveRasHaaAndShadda(ConversionOperation):
    arabic_name: str = "حذف السكون والشدة م تكرار الحرف المشدد"
    regs: list[QuranREWithMapping] = field(
        default_factory=lambda: [
            # shadda with qalqalah at the end (`قڇّ` -> `ققڇ`)
            QuranREWithMapping(
                f"M:<T:([{uth.qlqla_group}])><q:{ph.qlqla}><D0:{uth.shadda}>",
                f"<T:\\1\\1><q:{ph.qlqla}>",
                TajweedRuleType.TASHDEED,
                insert_taj_cond=lambda rules, _: (
                    TajweedRuleType.IDGHAM_KAMEL not in rules
                ),
            ),
            # shadda
            QuranREWithMapping(
                f"M:<T:(.)><D0:{uth.shadda}>",
                r"<T:\1\1>",
                TajweedRuleType.TASHDEED,
                insert_taj_cond=lambda rules, _: (
                    TajweedRuleType.IDGHAM_KAMEL not in rules
                ),
            ),
            # skoon
            QuranREWithMapping(
                f"M:{uth.ras_haaa}",
                r"",
                None,
            ),
        ]
    )
    ops_before: list[ConversionOperation] = field(
        default_factory=lambda: [
            CleanEnd(),
        ]
    )


class QuranPhonemesPhonetizer:
    def __init__(self):
        self.single_space_ops = [
            QuranREWithMapping(r"M:<r:\s+>", rf"<r:{uth.space}>", None),
            QuranREWithMapping(r"M:<r:(\s$|^\s)>", r"", None),
        ]

        self.ops = [
            DisassembleHrofMoqatta(),
            SpecialCases(),
            BeginWithHamzatWasl(),
            BeginWithSaken(),
            ConvertAlifMaksora(),
            NormalizeHmazat(),
            IthbatYaaYohie(),
            RemoveKasheeda(),
            RemoveHmzatWaslMiddle(),
            RemoveSkoonMostadeer(),
            SkoonMostateel(),
            RemoveTanweenFatahAtEndFromTaaMarboota(),
            MaddAlewad(),
            WawAlsalah(),
            EnlargeSmallLetters(),
            CleanEnd(),
            NormalizeTaa(),
            AddAlifIsmAllah(),
            PrepareGhonnaIdghamIqlab(),
            IltiqaaAlsaknan(),
            DeleteShaddaAtBeginning(),
            Ghonna(),
            Tasheel(),
            Imala(),
            Madd(),
            Qalqla(),
            RemoveRasHaaAndShadda(),
        ]

        self.rm_spaces_quran_re = QuranREWithMapping(f"M:{uth.space}", r"", None)

    def process(
        self, text: str, moshaf: MoshafAttributes, sura_idx: int = 0
    ) -> tuple[str, PhonetizerMappings]:
        mappings = init_mappings(text)

        for quran_re in self.single_space_ops:
            text, mappings = quran_re.sub(text, mappings)

        for op in self.ops:
            text, mappings = op.apply(text, moshaf, mappings, sura_idx=sura_idx)

        return text, mappings

    def remove_spaces(
        self, text: str, mappings: PhonetizerMappings
    ) -> tuple[str, PhonetizerMappings]:
        return self.rm_spaces_quran_re.sub(text, mappings)
