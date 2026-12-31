#!/usr/bin/env python3
"""Build reproducible .mcpack and .zip archives of a resource pack."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
import zipfile
from pathlib import Path

from pack import PackError, variants
from validate import load_json


def styled_manifest(path: Path, style: str) -> bytes:
    """Give a style its own identity, or clients would treat all styles as one pack."""
    manifest = load_json(path)
    try:
        for part in [manifest["header"], *manifest["modules"]]:
            part["uuid"] = str(uuid.uuid5(uuid.UUID(part["uuid"]), style))
        manifest["header"]["name"] = f"{manifest['header']['name']} ({style})"
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise PackError(f"cannot derive a style manifest from {path}") from error
    return (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()


def build_archive(path: Path, files: dict[str, bytes]) -> None:
    # Fixed order, timestamps and permissions; stored entries do not depend on the zlib version.
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(files):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, files[name])


def build(name: str, root: Path, out: Path, styles_dir: str, include: list[str]) -> list[Path]:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise PackError(f"invalid pack name: {name!r}")
    packs = variants(root, styles_dir, include)
    out.mkdir(parents=True, exist_ok=True)

    built: list[Path] = []
    sums: list[str] = []
    for style, files in packs.items():
        if "manifest.json" not in files:
            raise PackError(f"manifest.json not found in {root}")
        contents = {archive_name: path.read_bytes() for archive_name, path in files.items()}
        # A style that ships its own manifest keeps it untouched.
        if style and not (root / styles_dir / style / "manifest.json").is_file():
            contents["manifest.json"] = styled_manifest(files["manifest.json"], style)

        stem = f"{name}-{style}" if style else name
        mcpack = out / f"{stem}.mcpack"
        build_archive(mcpack, contents)
        data = mcpack.read_bytes()
        zipped = out / f"{stem}.zip"
        zipped.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        sums += [f"{digest}  {mcpack.name}", f"{digest}  {zipped.name}"]
        built += [mcpack, zipped]
        print(f"Built {mcpack} ({len(contents)} files, sha256={digest})")

    checksums = out / "SHA256SUMS.txt"
    checksums.write_text("\n".join(sums) + "\n", encoding="utf-8")
    return [*built, checksums]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default="build")
    parser.add_argument("--styles-dir", default="styles")
    parser.add_argument("--include", default="", help="extra entries, one per line")
    args = parser.parse_args()
    try:
        built = build(args.name, Path(args.root), Path(args.out), args.styles_dir, args.include.split())
    except PackError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1

    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        paths = "\n".join(path.as_posix() for path in built)
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"mcpack={built[0].as_posix()}\nfiles<<PACK_FILES\n{paths}\nPACK_FILES\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
