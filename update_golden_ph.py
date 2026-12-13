#!/usr/bin/env python3
"""Update only explicitly selected entries in the golden phonetization file.

Each golden entry is index-aligned with
``tests.conftest.load_quran_segments()``. This script phonetizes every
segment with the exact moshaf attributes used by the test fixture, then
updates only the indices passed via ``--ids``.

Writing is refused unless ``--ids`` is supplied, so an accidental run cannot
rewrite every entry. Every other entry is verified to be unchanged after the
new golden file is written.

Usage:
    # Show every current mismatch without writing anything
    uv run python update_golden_ph.py --dry-run

    # Update only the specified golden entry indices
    uv run python update_golden_ph.py --ids 2260 3557 4191
"""

from __future__ import annotations

import argparse
import json
import lzma
import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "pyproject.toml").is_file()
)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
os.chdir(REPO_ROOT)

from quran_transcript.phonetics.moshaf_attributes import MoshafAttributes
from tests.conftest import load_quran_segments, phonetize_parallel

GOLDEN_PATH = REPO_ROOT / "tests" / "quran-test-data" / "mualem_golden_ph.json.xz"

# Must match tests/conftest.py::quran_segs_phonetized_with_constat_moshaf
MOSHAF = MoshafAttributes(
    rewaya="hafs",
    madd_monfasel_len=3,
    madd_mottasel_len=4,
    madd_mottasel_waqf=5,
    madd_aared_len=6,
)


def current_entry(ph_out) -> dict:
    return {
        "ph": ph_out.phonemes,
        "sifat": [sifa.model_dump() for sifa in ph_out.sifat],
    }


def is_same(expected: dict, actual) -> bool:
    if expected["ph"] != actual.phonemes:
        return False

    expected_sifat = expected["sifat"]
    if len(expected_sifat) != len(actual.sifat):
        return False

    return all(
        exp == act.model_dump()
        for exp, act in zip(expected_sifat, actual.sifat, strict=True)
    )


def describe_changes(expected: dict, actual) -> list[str]:
    lines: list[str] = []

    if expected["ph"] != actual.phonemes:
        lines.append(f"    ph old: {expected['ph']}")
        lines.append(f"    ph new: {actual.phonemes}")

    expected_sifat = expected["sifat"]
    if len(expected_sifat) != len(actual.sifat):
        lines.append(f"    sifat count: {len(expected_sifat)} -> {len(actual.sifat)}")
        return lines

    for sifa_idx, (exp, act) in enumerate(
        zip(expected_sifat, actual.sifat, strict=True)
    ):
        act_dump = act.model_dump()
        if exp != act_dump:
            diff = {
                key: (exp.get(key), act_dump.get(key))
                for key in exp.keys() | act_dump.keys()
                if exp.get(key) != act_dump.get(key)
            }
            lines.append(f"    sifa {sifa_idx}: {diff}")

    return lines


def print_mismatch(
    idx: int,
    q_seg,
    expected: dict,
    actual,
) -> None:
    label = f"{q_seg.aya} " if q_seg.aya != "None" else ""
    print(f"\n[{idx}] {label}{q_seg.uth}")
    for line in describe_changes(expected, actual):
        print(line)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--golden",
        type=Path,
        default=GOLDEN_PATH,
        help=f"golden file to update (default: {GOLDEN_PATH})",
    )
    parser.add_argument(
        "--ids",
        nargs="+",
        type=int,
        metavar="IDX",
        help=(
            "golden entry indices to update; required for writing. "
            "All other entries are preserved."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show mismatches without writing the golden file",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=os.cpu_count() or 8,
        help="number of phonetization worker processes (default: all CPUs)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    golden_path = args.golden.resolve()

    if not golden_path.is_file():
        raise SystemExit(f"Golden file not found: {golden_path}")

    if args.ids is None and not args.dry_run:
        raise SystemExit(
            "Refusing to write without --ids.\n"
            "Use --dry-run to list every mismatch, or pass the exact indices:\n"
            "  uv run python update_golden_ph.py --ids 2260 3557 ..."
        )

    selected_ids = None
    if args.ids is not None:
        selected_ids = {int(idx) for idx in args.ids}
        print(f"Selected IDs: {len(selected_ids)}")

    print(f"Loading Quran segments from {REPO_ROOT} ...")
    q_segments = load_quran_segments()

    print(f"Phonetizing {len(q_segments)} segments with {args.workers} workers ...")
    ph_outs = phonetize_parallel(q_segments, MOSHAF, num_workers=args.workers)

    print(f"Reading golden file: {golden_path}")
    with lzma.open(golden_path, "rt", encoding="utf-8") as f:
        golden = json.load(f)

    if len(golden) != len(ph_outs):
        raise SystemExit(
            f"Length mismatch: golden={len(golden)} current={len(ph_outs)}"
        )

    if selected_ids is not None:
        invalid_ids = sorted(
            idx for idx in selected_ids if idx < 0 or idx >= len(golden)
        )
        if invalid_ids:
            raise SystemExit(f"IDs out of range 0..{len(golden) - 1}: {invalid_ids}")

    mismatched: list[int] = []
    for idx, (q_seg, expected, actual) in enumerate(
        zip(q_segments, golden, ph_outs, strict=True)
    ):
        if is_same(expected, actual):
            continue

        mismatched.append(idx)
        if selected_ids is None or idx in selected_ids:
            print_mismatch(idx, q_seg, expected, actual)

    print(
        f"\nFound {len(mismatched)} affected "
        f"entr{'y' if len(mismatched) == 1 else 'ies'}."
    )

    if selected_ids is not None:
        not_mismatching = sorted(selected_ids - set(mismatched))
        if not_mismatching:
            raise SystemExit(
                "These selected IDs do not currently mismatch the golden file, "
                f"so nothing was written: {not_mismatching}"
            )

        unselected = sorted(set(mismatched) - selected_ids)
        if unselected:
            print(
                "\nWARNING: these affected IDs were NOT selected and will be "
                f"left unchanged: {unselected}"
            )

        print(f"Selected {len(selected_ids)} of {len(mismatched)} affected entries.")

    if args.dry_run:
        print("Dry run: golden file was not modified.")
        return

    if not mismatched:
        print("Golden file already matches current code; nothing written.")
        return

    updates = {idx: current_entry(ph_outs[idx]) for idx in selected_ids}

    # Free the large phonetization outputs before verification.
    del ph_outs

    for idx, entry in updates.items():
        golden[idx] = entry

    fd, tmp_name = tempfile.mkstemp(
        prefix=golden_path.name + ".",
        suffix=".tmp",
        dir=golden_path.parent,
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        print(
            f"Writing golden file with {len(updates)} updated "
            f"entr{'y' if len(updates) == 1 else 'ies'} "
            f"({len(golden) - len(updates)} preserved) ..."
        )
        with lzma.open(tmp_path, "wt", encoding="utf-8", preset=9) as f:
            json.dump(golden, f, ensure_ascii=False, indent=2)

        print("Verifying the new golden file ...")
        with lzma.open(tmp_path, "rt", encoding="utf-8") as f:
            written = json.load(f)

        if len(written) != len(golden):
            raise RuntimeError(
                f"verification failed: wrote {len(written)} entries, "
                f"expected {len(golden)}"
            )

        for idx, (new_entry, expected_entry) in enumerate(
            zip(written, golden, strict=True)
        ):
            if new_entry != expected_entry:
                raise RuntimeError(f"verification failed at entry {idx}")

        os.chmod(tmp_path, golden_path.stat().st_mode)
        os.replace(tmp_path, golden_path)

    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise

    print(
        f"Updated {len(updates)} selected "
        f"entr{'y' if len(updates) == 1 else 'ies'} in {golden_path}; "
        "all other entries are unchanged."
    )


if __name__ == "__main__":
    main()
