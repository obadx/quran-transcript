#!/usr/bin/env python3
"""Build the current quran-transcript working tree for the browser demo.

The browser demo runs quran-transcript through Pyodide.  During development we
want the wheel installed in the browser to come from the *current source tree*,
not from PyPI, so this script:

  1. runs ``uv build --wheel`` on the repository root,
  2. relaxes wheel metadata for Pyodide (numpy/pydantic ranges, drops the
     native Levenshtein requirement),
  3. replaces the wheel in ``ann-web-demo/data/``,
  4. regenerates ``data/moshaf_schema.json`` from the current source,
  5. writes ``data/manifest.json`` consumed by ``quran.js``.

Usage (from the repository root)::

    uv run python ann-web-demo/tools/build_dev_wheel.py
    uv run python ann-web-demo/tools/build_dev_wheel.py --serve
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
DATA = APP / "data"

REPLACEMENTS = {
    "numpy>=2.2.6": "numpy>=2.2",
    "pydantic>=2.12.5": "pydantic>=2.9",
}
DROP_PREFIXES = ("levenshtein",)

VENDOR_REQUIRED = (
    "attrs-*.whl",
    "fuzzysearch-*.whl",
    "xmltodict-*.whl",
    "Levenshtein.py",
)

SCHEMA_CODE = """
import json
from quran_transcript import MoshafAttributes

DEMO_REQUIRED = {
    "rewaya": "hafs",
    "madd_monfasel_len": 4,
    "madd_mottasel_len": 4,
    "madd_mottasel_waqf": 4,
    "madd_aared_len": 4,
    "tasheel_or_madd": "madd",
}
defaults = {}
for name, field in MoshafAttributes.model_fields.items():
    if not field.is_required():
        defaults[name] = field.default
defaults.update(DEMO_REQUIRED)
print(json.dumps(
    {"schema": MoshafAttributes.model_json_schema(), "defaults": defaults},
    ensure_ascii=False,
))
"""


def record_line(name: str, data: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
    return f"{name},sha256={digest.decode()},{len(data)}"


def relax_wheel_metadata(wheel_path: Path) -> None:
    with zipfile.ZipFile(wheel_path) as zf:
        entries = {name: zf.read(name) for name in zf.namelist()}

    meta_name = next(n for n in entries if n.endswith(".dist-info/METADATA"))
    lines = entries[meta_name].decode().splitlines()
    new_lines = []
    for line in lines:
        if not line.startswith("Requires-Dist:"):
            new_lines.append(line)
            continue
        requirement = line.split(":", 1)[1].strip()
        if any(requirement.lower().startswith(prefix) for prefix in DROP_PREFIXES):
            print(f"  dropped requirement: {requirement}")
            continue
        for old, new in REPLACEMENTS.items():
            if requirement.startswith(old):
                print(f"  relaxed requirement: {requirement} -> {new}")
                requirement = new
                break
        new_lines.append(f"Requires-Dist: {requirement}")
    entries[meta_name] = ("\n".join(new_lines) + "\n").encode()

    record_name = next(n for n in entries if n.endswith(".dist-info/RECORD"))
    record = [
        record_line(name, data)
        for name, data in entries.items()
        if name != record_name and not name.endswith(".pyc")
    ]
    record.append(f"{record_name},,")
    entries[record_name] = ("\n".join(record) + "\n").encode()

    with zipfile.ZipFile(wheel_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)


def wheel_version(wheel_path: Path) -> str:
    with zipfile.ZipFile(wheel_path) as zf:
        meta_name = next(n for n in zf.namelist() if n.endswith(".dist-info/METADATA"))
        for line in zf.read(meta_name).decode().splitlines():
            if line.startswith("Version: "):
                return line.split(": ", 1)[1].strip()
    raise RuntimeError(f"No Version field in {wheel_path.name}")


def build_wheel() -> Path:
    with tempfile.TemporaryDirectory(prefix="ann-web-wheel-") as tmp:
        cmd = ["uv", "build", "--wheel", "--out-dir", tmp, str(ROOT)]
        print("Building current quran-transcript wheel with `uv build --wheel`...")
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if result.returncode != 0:
            sys.stderr.write(result.stdout)
            sys.stderr.write(result.stderr)
            raise SystemExit("uv build failed")
        wheels = list(Path(tmp).glob("quran_transcript-*.whl"))
        if len(wheels) != 1:
            raise SystemExit(
                f"Expected one quran_transcript wheel, found: {[w.name for w in wheels]}"
            )
        src = wheels[0]
        version = wheel_version(src)
        wheel_name = f"quran_transcript-{version}-py3-none-any.whl"
        target = DATA / wheel_name
        tmp_copy = DATA / f".{wheel_name}.tmp"
        shutil.copy2(src, tmp_copy)
        tmp_copy.replace(target)
        return target


def generate_schema() -> dict:
    env = os.environ.copy()
    src_path = str(ROOT / "src")
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = src_path + (os.pathsep + existing if existing else "")

    attempts = [
        [sys.executable, "-c", SCHEMA_CODE],
        ["uv", "run", "--quiet", "--project", str(ROOT), "python", "-c", SCHEMA_CODE],
    ]
    last_error = ""
    for cmd in attempts:
        try:
            result = subprocess.run(
                cmd, cwd=ROOT, env=env, capture_output=True, text=True
            )
        except FileNotFoundError as exc:
            last_error = str(exc)
            continue
        if result.returncode == 0 and result.stdout.strip():
            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError as exc:
                last_error = f"invalid JSON from {cmd[0]}: {exc}"
                continue
        last_error = (result.stderr or result.stdout or "").strip()
    raise SystemExit(f"Could not regenerate moshaf schema: {last_error}")


def write_manifest(wheel_path: Path, wheel_sha: str) -> None:
    deps = []
    for pattern in ("attrs-*.whl", "fuzzysearch-*.whl", "xmltodict-*.whl"):
        matches = sorted(p.name for p in DATA.glob(pattern))
        if not matches:
            raise SystemExit(f"Missing vendored dependency matching {pattern} in {DATA}")
        deps.extend(matches)
    manifest = {
        "wheel": wheel_path.name,
        "version": wheel_version(wheel_path),
        "build": wheel_sha,
        "deps": deps,
        "levenshtein": "Levenshtein.py",
    }
    (DATA / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"  wrote {DATA / 'manifest.json'} ({wheel_path.name})")


def serve(port: int) -> None:
    import functools
    import http.server

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(APP))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"\nServing {APP} at http://127.0.0.1:{port}/  (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--serve", action="store_true", help="serve the demo after building")
    parser.add_argument("--port", type=int, default=8765, help="port for --serve")
    args = parser.parse_args()

    missing = []
    for pattern in VENDOR_REQUIRED:
        if not list(DATA.glob(pattern)):
            missing.append(pattern)
    if missing:
        raise SystemExit(
            "Missing vendored files in ann-web-demo/data: "
            + ", ".join(missing)
            + "\nCopy them from ../quran-muaalem/web/data/."
        )

    old_wheels = list(DATA.glob("quran_transcript-*.whl"))
    wheel_path = build_wheel()
    print(f"  wheel ready: {wheel_path.name} ({wheel_path.stat().st_size / 1e6:.1f} MB)")
    relax_wheel_metadata(wheel_path)
    wheel_sha = hashlib.sha256(wheel_path.read_bytes()).hexdigest()[:12]
    print(f"  metadata relaxed for Pyodide (build {wheel_sha})")

    for old in old_wheels:
        if old != wheel_path and old.exists():
            old.unlink()
            print(f"  removed stale {old.name}")

    print("Regenerating Moshaf schema from current source...")
    schema_payload = generate_schema()
    (DATA / "moshaf_schema.json").write_text(
        json.dumps(schema_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"  wrote {DATA / 'moshaf_schema.json'}")

    write_manifest(wheel_path, wheel_sha)
    print("\nDone. Dev wheel is ready.")
    if args.serve:
        serve(args.port)
    else:
        print(f"Run: python3 -m http.server {args.port} --directory ann-web-demo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
