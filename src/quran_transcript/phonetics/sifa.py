import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from ..alphabet import phonetic_groups as phg
from ..alphabet import phonetics as ph
from ..alphabet import uthmani as uth
from .conv_base_operation import init_mappings
from .moshaf_attributes import MoshafAttributes
from .operations import (
    CleanEnd,
    ConvertAlifMaksora,
    DeleteShaddaAtBeginning,
    DisassembleHrofMoqatta,
    EnlargeSmallLetters,
    IltiqaaAlsaknan,
    MaddAlewad,
    NormalizeHmazat,
    NormalizeTaa,
    PrepareGhonnaIdghamIqlab,
    RemoveHmzatWaslMiddle,
    RemoveKasheeda,
    RemoveSkoonMostadeer,
    RemoveTanweenFatahAtEndFromTaaMarboota,
    SkoonMostateel,
    SpecialCases,
    WawAlsalah,
)


class SifaOutput(BaseModel):
    phonemes: str
    hams_or_jahr: Literal["hams", "jahr"]
    shidda_or_rakhawa: Literal["shadeed", "between", "rikhw"]
    tafkheem_or_taqeeq: Literal["mofakham", "moraqaq", "low_mofakham"]
    itbaq: Literal["monfateh", "motbaq"]
    safeer: Literal["safeer", "no_safeer"]
    qalqla: Literal["moqalqal", "not_moqalqal"]
    tikraar: Literal["mokarar", "not_mokarar"]
    tafashie: Literal["motafashie", "not_motafashie"]
    istitala: Literal["mostateel", "not_mostateel"]
    ghonna: Literal["maghnoon", "not_maghnoon"]


_CORE_GROUP = "|".join([f"{c}+" for c in phg.core])
_CHUNK_PHONMES_RE = re.compile(f"((?:{_CORE_GROUP})[{phg.residuals}]?)")


def chunck_phonemes(phonetic_script: str) -> list[str]:
    """Chunk phonemes into groups
    Example:
    Inpupt: قَاالَ
    Output:
    قَ
    اا
    لَ
    """
    return _CHUNK_PHONMES_RE.findall(phonetic_script)


ISM_ALLAH_REG_SPACE_OR_START = "|".join(
    [
        f"{ph.hamza}{ph.fatha}{ph.baa}{ph.kasra}",
        f"[{ph.baa}{ph.lam}]{ph.kasra}",
        f"[{ph.hamza}{ph.taa}{ph.faa}{ph.waw}]{ph.fatha}",
        f"{ph.waw}{ph.fatha}{ph.taa}{ph.fatha}",
        f"[{ph.faa}{ph.waw}]{ph.fatha}{ph.lam}{ph.kasra}",
        f"{ph.hamza}{ph.fatha}{ph.alif}{{6}}",
        f"{ph.hamza}{ph.fatha}{ph.hamza_mosahala}",
    ]
)
ISM_ALLAH_REG_MIDDLE = "|".join(
    [
        f"[{ph.meem_mokhfah}{ph.meem}]{{3}}{ph.baa}{ph.kasra}",
        f"{ph.waw}{{3}}{ph.fatha}",
        f"{ph.waw}{{3}}{ph.fatha}{ph.lam}{ph.kasra}",
        f"{ph.waw}{{3}}{ph.fatha}{ph.taa}{ph.fatha}",
        f"{ph.noon_mokhfah}{{3}}[{ph.faa}{ph.taa}]{ph.fatha}",
        f"{ph.noon_mokhfah}{{3}}{ph.faa}{ph.fatha}{ph.lam}{ph.kasra}",
        f"{ph.lam}{{2}}{ph.kasra}",
    ]
)

# NOTE: we are using here positive lookahead becuase python regs does not support aratic harakat as work bounddary but
# rust spports it. so for rust we will simple replace `(?={uth.sapace})` with `\b`
PHONEME_WITH_LAAM_ALLH_REG = f"(?:(?:^|{uth.space})(?:{ISM_ALLAH_REG_SPACE_OR_START})|{ISM_ALLAH_REG_MIDDLE}|{uth.space})({ph.lam}{{2}}){ph.fatha}{ph.alif}{{2,6}}{ph.haa}(?:[{phg.harakat}](?={uth.space})|$|{ph.dama}{ph.meem}{{3,4}})"

LAAM_REG = f"({ph.lam}+)[{phg.residuals}]?"
ALIF_REG = f"{ph.fatha}({ph.alif}{{2,6}})"


@dataclass
class SpecialRaaPattern:
    pattern: str
    attr_name: str


SPECIAL_RAA_PATTERNS = [
    SpecialRaaPattern(
        pattern=f"{ph.faa}{ph.kasra}({ph.raa}){uth.ras_haaa}{ph.qaf}{ph.kasra}{ph.noon}",
        attr_name="raa_firq",
    ),
    SpecialRaaPattern(
        pattern=f"{uth.hamzat_wasl}{uth.lam}{uth.ras_haaa}{uth.qaf}{uth.kasra}{uth.taa_mofakhama}{uth.ras_haaa}({uth.raa})$",
        attr_name="raa_alqitr",
    ),
    SpecialRaaPattern(
        pattern=f"{uth.meem}{uth.kasra}{uth.saad}{uth.ras_haaa}({uth.raa})$",
        attr_name="raa_misr",
    ),
    SpecialRaaPattern(
        pattern=f"{uth.waw}{uth.fatha}{uth.noon}{uth.dama}{uth.thaal}{uth.dama}({uth.raa})$",
        attr_name="raa_nudhur",
    ),
    SpecialRaaPattern(
        pattern=f"[{uth.hamza}{uth.yaa}]{uth.fatha}{uth.seen}{uth.ras_haaa}({uth.raa})$",
        attr_name="raa_yasr",
    ),
]

RAA_REG = f"({uth.raa})[{uth.harakat_group}{uth.shadda}{uth.ras_haaa}{uth.imala_sign}]?"

# NOTE: Tried my best not to use lookahed/lookbedind to be comptile with rust resgs but it affects correctness
# which is not acceptable
TARQEEQ_CASES = [
    # الراء المكسروة أو المشددة بكسر
    # 0 lookback
    f"({uth.raa}){uth.shadda}?[{uth.kasra}{uth.imala_sign}]",
    # رااء ساكنة قبلها مكسور وليس بعده حرف استعلاء
    # 1 lookback
    f"(?<={uth.kasra})({uth.raa})(?:{uth.ras_haaa}[^{phg.tafkheem}]|[{uth.ras_haaa}{uth.shadda}]$|$)",
    # راء ساكنة قبلها ساكن غير متعلها قلها مكسور
    # 3 lookback
    f"(?<={uth.kasra}[^{phg.tafkheem}]{uth.ras_haaa})({uth.raa})(?:[{uth.ras_haaa}{uth.shadda}]|$)",
    # راء ساكنة قلها ياء مدية أو لين
    # 2/3 lookback
    f"(?<=[{uth.kasra}{uth.fatha}]{uth.yaa}){uth.ras_haaa}?({uth.raa})(?:[{uth.ras_haaa}{uth.shadda}]|$)",
]
TARQEEQ_REG = "|".join(f"(?:{c})" for c in TARQEEQ_CASES)


class QuranSifatProcessor:
    def __init__(self):
        self.phoneme_with_laam_allah_reg = re.compile(PHONEME_WITH_LAAM_ALLH_REG)
        self.laam_reg = re.compile(LAAM_REG)
        self.alif_reg = re.compile(ALIF_REG)
        self.raa_reg = re.compile(RAA_REG)
        self.tarqeeq_reg = re.compile(TARQEEQ_REG)
        self.special_raa_regs = [re.compile(p.pattern) for p in SPECIAL_RAA_PATTERNS]

        self.raa_quran_re_ops = [
            DisassembleHrofMoqatta(),
            SpecialCases(),
            ConvertAlifMaksora(),
            NormalizeHmazat(),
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
            PrepareGhonnaIdghamIqlab(),
            IltiqaaAlsaknan(),
            DeleteShaddaAtBeginning(),
        ]

    def parse_tafkheem_sifa(
        self, phonemes: list[str], idx: int
    ) -> Literal["mofakham", "moraqaq", "low_mofakham"]:
        p_group = phonemes[idx]

        # ghonna for noon
        if p_group[0] == ph.noon_mokhfah:
            if idx == 0:
                raise ValueError("Noon Mokhfaa comes in the middle not at the start")
            elif idx == len(phonemes) - 1:
                raise ValueError("Noon Mokhfaa comes in the middle not at the end")
            elif phonemes[idx + 1][0] in phg.tafkheem:
                return "mofakham"
            else:
                return "moraqaq"

        # alif
        if p_group[0] == ph.alif:
            if idx == 0:
                raise ValueError(
                    f"For Letter alif: `{ph.alif}` can not start  a phoneme script"
                )
            elif phonemes[idx - 1][0] in (phg.tafkheem + ph.raa):
                return "mofakham"
            else:
                return "moraqaq"

        # اسم الله
        if (
            phonemes[idx][0] in (ph.ghyn + ph.khaa + ph.qaf)
            and phonemes[idx][-1] == ph.kasra
        ):
            return "low_mofakham"
        return "mofakham" if phonemes[idx][0] in phg.tafkheem else "moraqaq"

    def lam_tafkheem_tarqeeq_finder(
        self,
        phonetic_script_with_space: str,
    ) -> list[Literal["mofakham", "moraqaq"]]:
        """findes lam in script and returns tafkheem or tarqeeq for
        every lam

        This specially created to handel lam of the name of Allah
        """
        # phoneme_with_laam_Allh_reg = f"(?<!{ph.jeem})(?<!{ph.daal})(?<!{ph.taa}{ph.fatha}{ph.waw})(.{uth.space}?{ph.lam}{{2}}){ph.fatha}{ph.alif}{{2,6}}{ph.haa}(?!{ph.dama}{ph.meem}(?!{ph.meem}))"

        lam_poses = []
        for match in self.laam_reg.finditer(phonetic_script_with_space):
            lam_poses.append(match.start(1))

        pos_to_phoneme_before_lam_Allah = {}
        for match in self.phoneme_with_laam_allah_reg.finditer(
            phonetic_script_with_space
        ):
            pos = match.start(1)
            for haraka_pos in range(pos - 1, -1, -1):
                if phonetic_script_with_space[haraka_pos] in phg.harakat:
                    pos_to_phoneme_before_lam_Allah[pos] = phonetic_script_with_space[
                        haraka_pos
                    ]
                    break

        outputs: list[Literal["mofakham", "moraqaq"]] = []
        for lam_pos in lam_poses:
            if lam_pos in pos_to_phoneme_before_lam_Allah:
                if pos_to_phoneme_before_lam_Allah[lam_pos] == ph.kasra:
                    outputs.append("moraqaq")
                else:
                    outputs.append("mofakham")
            else:
                outputs.append("moraqaq")
        return outputs

    def alif_tafkheem_tarqeeq_finder(
        self,
        phonetic_script_with_space: str,
    ) -> list[Literal["mofakham", "moraqaq"] | None]:
        """findes alif in script and returns tafkheem or tarqeeq for
        every madd alif

        This specially created to handel alif after lam اسم الله
        """
        # phoneme_with_laam_Allh_reg = f"(?<!{ph.jeem})(?<!{ph.daal})(?<!{ph.taa}{ph.fatha}{ph.waw})(.){uth.space}?{ph.lam}{{2}}{ph.fatha}({ph.alif}{{2,6}}){ph.haa}(?!{ph.dama}{ph.meem}(?!{ph.meem}))"

        alif_poses = []
        for match in self.alif_reg.finditer(phonetic_script_with_space):
            alif_poses.append(match.start(1))

        pos_to_phoneme_before_lam_Allah = {}
        for match in self.phoneme_with_laam_allah_reg.finditer(
            phonetic_script_with_space
        ):
            pos = match.start(1)
            for haraka_pos in range(pos - 1, -1, -1):
                if phonetic_script_with_space[haraka_pos] in phg.harakat:
                    pos_to_phoneme_before_lam_Allah[pos + 3] = (
                        phonetic_script_with_space[haraka_pos]
                    )
                    break

        outputs = []
        for alif_pos in alif_poses:
            if alif_pos in pos_to_phoneme_before_lam_Allah:
                if pos_to_phoneme_before_lam_Allah[alif_pos] == ph.kasra:
                    outputs.append("moraqaq")
                else:
                    outputs.append("mofakham")
            else:
                outputs.append(None)
        return outputs

    def raa_tafkheem_tarqeeq_finder(
        self,
        uthmani_script: str,
        moshaf: MoshafAttributes,
    ) -> list[Literal["mofakham", "moraqaq"]]:
        """findes lam in script and returns tafkheem or tarqeeq for
        every madd alif

        This specially created to handel alif after lam اسم الله
        """
        clean_text = uthmani_script
        mappings = init_mappings(uthmani_script)
        for op in self.raa_quran_re_ops:
            clean_text, mappings = op.apply(clean_text, moshaf, mappings)

        raa_poses = []
        for match in self.raa_reg.finditer(clean_text):
            raa_poses.append(match.start(1))

        tafkheem_poses = set()
        tarqeeq_poses = set()
        for special_patt, special_reg in zip(
            SPECIAL_RAA_PATTERNS, self.special_raa_regs
        ):
            match = special_reg.search(clean_text)
            if match:
                attr_val = getattr(moshaf, special_patt.attr_name)
                pos = match.start(1)
                if attr_val == "tafkheem":
                    tafkheem_poses.add(pos)
                elif attr_val == "tarqeeq":
                    tarqeeq_poses.add(pos)

        for match in self.tarqeeq_reg.finditer(clean_text):
            for g_idx in range(1, len(TARQEEQ_CASES) + 1):
                if match.group(g_idx):
                    pos = match.start(g_idx)
                    if pos not in tafkheem_poses:
                        tarqeeq_poses.add(pos)
                        break

        outputs = []
        for pos in raa_poses:
            if pos in tarqeeq_poses:
                outputs.append("moraqaq")
            else:
                outputs.append("mofakham")

        return outputs

    def process_sifat(
        self, uthmani_script: str, phonetic_script: str, moshaf: MoshafAttributes
    ) -> list[SifaOutput]:
        phonenemes_groups = chunck_phonemes(phonetic_script)
        outputs = []
        lam_tafkheem_and_tarqeeq = self.lam_tafkheem_tarqeeq_finder(phonetic_script)
        alif_tafkheem_and_tarqeeq = self.alif_tafkheem_tarqeeq_finder(phonetic_script)
        raa_tafkheem_tarqeeq = self.raa_tafkheem_tarqeeq_finder(uthmani_script, moshaf)
        lam_idx = 0
        alif_idx = 0
        raa_idx = 0
        for idx in range(len(phonenemes_groups)):
            p = phonenemes_groups[idx][0]
            hams = "hams" if p in phg.hams else "jahr"
            shidda = (
                "shadeed"
                if p in phg.shidda
                else "between"
                if p in phg.between_shidda_rakhawa
                else "rikhw"
            )

            tafkheem = self.parse_tafkheem_sifa(phonenemes_groups, idx)
            if phonenemes_groups[idx][0] == ph.lam:
                tafkheem = lam_tafkheem_and_tarqeeq[lam_idx]
                lam_idx += 1
            elif phonenemes_groups[idx][0] == ph.alif:
                alif_state = alif_tafkheem_and_tarqeeq[alif_idx]
                if alif_state is not None:
                    tafkheem = alif_state
                alif_idx += 1
            elif phonenemes_groups[idx][0] == ph.raa:
                tafkheem = raa_tafkheem_tarqeeq[raa_idx]
                raa_idx += 1

            itbaq = "motbaq" if p in phg.itbaaq else "monfateh"
            safeer = "safeer" if p in phg.safeer else "no_safeer"
            qalqa = (
                "moqalqal"
                if phonenemes_groups[idx][-1] not in phg.harakat and p in phg.qalqal
                else "not_moqalqal"
            )
            tikrar = "mokarar" if p in phg.tikrar else "not_mokarar"
            tafashie = "motafashie" if p in phg.tafashie else "not_motafashie"
            istitala = "mostateel" if p in phg.istitala else "not_mostateel"
            ghonna = "maghnoon" if p in phg.ghonna else "not_maghnoon"
            outputs.append(
                SifaOutput(
                    phonemes=phonenemes_groups[idx],
                    hams_or_jahr=hams,
                    shidda_or_rakhawa=shidda,
                    tafkheem_or_taqeeq=tafkheem,
                    itbaq=itbaq,
                    safeer=safeer,
                    qalqla=qalqa,
                    tikraar=tikrar,
                    tafashie=tafashie,
                    istitala=istitala,
                    ghonna=ghonna,
                )
            )

        return outputs
