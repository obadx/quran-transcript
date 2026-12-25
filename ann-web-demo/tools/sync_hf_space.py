#!/usr/bin/env python3
"""Create/sync the ann-web-demo static app to a Hugging Face Space.

Usage:
    uv run --with huggingface_hub python ann-web-demo/tools/sync_hf_space.py

The HF_TOKEN is read from the environment or from the repository-root .env
file (so it never has to be pasted into the command line).

The Space is a *static* Space; no hardware or build command is needed. Only
the runtime files (including the dev quran-transcript wheel in data/) and the
Space README card are uploaded.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
REPO_ROOT = APP.parent
SPACE_README = Path(__file__).resolve().with_name("hf_space_README.md")
DEFAULT_SPACE_ID = "obadx/ann-web-demo"

RUNTIME_PATTERNS = [
    "index.html",
    "app.css",
    "app.js",
    "audio.js",
    "i18n.js",
    "quran.js",
    "data/**",
    "fonts/**",
]


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key.strip()] = value
    return values


def current_wheel_name() -> str | None:
    manifest_path = APP / "data" / "manifest.json"
    if not manifest_path.exists():
        return None
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    wheel = manifest.get("wheel")
    return wheel if isinstance(wheel, str) and wheel else None


def get_token() -> str:
    token = os.environ.get("HF_TOKEN", "").strip()
    if token:
        return token
    token = read_env_file(REPO_ROOT / ".env").get("HF_TOKEN", "").strip()
    if not token:
        raise SystemExit(
            "HF_TOKEN is not set. Add it to the environment or repository .env."
        )
    return token


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--space-id", default=DEFAULT_SPACE_ID)
    parser.add_argument("--private", action="store_true")
    parser.add_argument("--readme-only", action="store_true")
    parser.add_argument("--app-only", action="store_true")
    args = parser.parse_args()
    if args.readme_only and args.app_only:
        raise SystemExit("Choose at most one of --readme-only / --app-only")

    try:
        from huggingface_hub import HfApi
    except ImportError:
        raise SystemExit(
            "huggingface_hub is required. Run with:\n"
            "  uv run --with huggingface_hub python ann-web-demo/tools/sync_hf_space.py"
        )

    if not SPACE_README.exists():
        raise SystemExit(f"Missing Space README: {SPACE_README}")

    token = get_token()
    api = HfApi(token=token)

    try:
        api.create_repo(
            repo_id=args.space_id,
            repo_type="space",
            space_sdk="static",
            private=args.private,
            exist_ok=True,
        )
        print(f"Space ready: {args.space_id}")
    except Exception as exc:
        print(f"Could not create/access Space '{args.space_id}': {exc}")
        sys.exit(1)

    if not args.readme_only:
        api.upload_folder(
            folder_path=str(APP),
            repo_id=args.space_id,
            repo_type="space",
            allow_patterns=RUNTIME_PATTERNS,
            ignore_patterns=["**/__pycache__/**"],
            commit_message="Sync recitation annotation web app",
        )
        print("Uploaded runtime files (including data/ dev wheel and fonts/)")

        expected_wheel = current_wheel_name()
        if expected_wheel:
            remote_files = api.list_repo_files(
                repo_id=args.space_id, repo_type="space"
            )
            stale_wheels = [
                path
                for path in remote_files
                if path.startswith("data/quran_transcript-")
                and path.endswith(".whl")
                and path.rsplit("/", 1)[-1] != expected_wheel
            ]
            for path in stale_wheels:
                api.delete_file(
                    path_in_repo=path,
                    repo_id=args.space_id,
                    repo_type="space",
                    commit_message=f"Remove stale wheel {path.rsplit('/', 1)[-1]}",
                )
                print(f"Removed stale Space wheel: {path}")

    if not args.app_only:
        api.upload_file(
            path_or_fileobj=str(SPACE_README),
            path_in_repo="README.md",
            repo_id=args.space_id,
            repo_type="space",
            commit_message="Update Space card",
        )
        print("Uploaded Space README.md")

    slug = args.space_id.replace("/", "-").replace("_", "-")
    print(f"Space page: https://huggingface.co/spaces/{args.space_id}")
    print(f"Direct app: https://{slug}.static.hf.space")


if __name__ == "__main__":
    main()
