#!/usr/bin/env python3
"""Validate a Minecraft Bedrock resource pack and its style overlays."""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import uuid
from fnmatch import fnmatchcase
from pathlib import Path

from pack import PackError, variants

# Bedrock accepts comments in JSON. Strings are matched first so "//" inside them survives.
COMMENTS = re.compile(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', re.DOTALL)


def load_json(path: Path) -> object:
    text = path.read_text(encoding="utf-8-sig")
    try:
        return json.loads(COMMENTS.sub(lambda m: m.group(1) or "", text))
    except ValueError as error:
        raise PackError(f"invalid JSON in {path}: {error}") from error


def check_manifest(path: Path) -> None:
    manifest = load_json(path)
    if not isinstance(manifest, dict) or manifest.get("format_version") not in (2, 3):
        raise PackError(f"{path}: format_version must be 2 or 3")
    header = manifest.get("header")
    modules = manifest.get("modules")
    if not isinstance(header, dict) or not isinstance(modules, list):
        raise PackError(f"{path}: header and modules are required")
    if not any(isinstance(m, dict) and m.get("type") == "resources" for m in modules):
        raise PackError(f"{path}: no resources module")

    seen = set()
    for part in [header, *modules]:
        try:
            identifier = uuid.UUID(part["uuid"])
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise PackError(f"{path}: missing or invalid uuid") from error
        if identifier in seen:
            raise PackError(f"{path}: duplicate uuid {identifier}")
        seen.add(identifier)
        version = part.get("version")
        triple = isinstance(version, list) and len(version) == 3 and all(type(v) is int for v in version)
        if not triple and not (manifest["format_version"] == 3 and isinstance(version, str)):
            raise PackError(f"{path}: invalid version {version!r}")


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        data = handle.read(24)
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise PackError(f"invalid PNG: {path}")
    return struct.unpack(">II", data[16:24])


def parse_sizes(lines: str) -> list[tuple[str, tuple[int, int]]]:
    rules = []
    for line in filter(None, map(str.strip, lines.splitlines())):
        match = re.fullmatch(r"(.+?)\s*=\s*(\d+)x(\d+)", line)
        if not match:
            raise PackError(f"invalid image size rule: {line!r} (expected pattern=WxH)")
        rules.append((match[1], (int(match[2]), int(match[3]))))
    return rules


def validate(root: Path, styles_dir: str, include: list[str], image_sizes: str = "") -> None:
    rules = parse_sizes(image_sizes)
    matched = set()
    for style, files in variants(root, styles_dir, include).items():
        if "manifest.json" not in files:
            raise PackError(f"manifest.json not found in {root}")
        check_manifest(files["manifest.json"])
        for name, path in files.items():
            if name.endswith(".json") and name != "manifest.json":
                load_json(path)
            if name.endswith(".png"):
                size = png_size(path)
                for pattern, expected in rules:
                    if fnmatchcase(name, pattern):
                        matched.add(pattern)
                        if size != expected:
                            raise PackError(f"{path}: expected {expected[0]}x{expected[1]}, got {size[0]}x{size[1]}")
        print(f"Validated {style or 'base'} pack ({len(files)} files)")

    # A rule that matches nothing is almost always a typo that would disable the check.
    for pattern, _ in rules:
        if pattern not in matched:
            raise PackError(f"image size rule matches no files: {pattern}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--styles-dir", default="styles")
    parser.add_argument("--include", default="", help="extra entries, one per line")
    parser.add_argument("--image-sizes", default="", help="pattern=WxH, one per line")
    args = parser.parse_args()
    try:
        validate(Path(args.root), args.styles_dir, args.include.split(), args.image_sizes)
    except PackError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
