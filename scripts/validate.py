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
VERSION_STRING = re.compile(
    r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?"
)


def load_json(path: Path) -> object:
    text = path.read_text(encoding="utf-8-sig")
    try:
        return json.loads(COMMENTS.sub(lambda m: m.group(1) or "", text))
    except ValueError as error:
        raise PackError(f"invalid JSON in {path}: {error}") from error


def check_manifest(path: Path) -> None:
    manifest = load_json(path)
    if (
        not isinstance(manifest, dict)
        or type(manifest.get("format_version")) is not int
        or manifest["format_version"] not in (2, 3)
    ):
        raise PackError(f"{path}: format_version must be 2 or 3")
    format_version = manifest["format_version"]
    header = manifest.get("header")
    modules = manifest.get("modules")
    if not isinstance(header, dict) or not isinstance(modules, list):
        raise PackError(f"{path}: header and modules are required")
    if not isinstance(header.get("name"), str) or not header["name"].strip():
        raise PackError(f"{path}: header.name is required")
    if format_version == 3:
        metadata = manifest.get("metadata")
        authors = metadata.get("authors") if isinstance(metadata, dict) else None
        if not isinstance(authors, list) or not authors or not all(
            isinstance(author, str) and author.strip() for author in authors
        ):
            raise PackError(f"{path}: metadata.authors is required for format_version 3")
    if not any(
        isinstance(module, dict) and module.get("type") == "resources"
        for module in modules
    ):
        raise PackError(f"{path}: no resources module")

    min_engine_version = header.get("min_engine_version")
    if not is_version(min_engine_version, format_version) and not (
        format_version == 3 and is_version(min_engine_version, 2)
    ):
        raise PackError(f"{path}: invalid or missing header.min_engine_version")

    seen = set()
    parts = [("header", header)] + [
        (f"module {i}", module) for i, module in enumerate(modules)
    ]
    for label, part in parts:
        if not isinstance(part, dict):
            raise PackError(f"{path}: {label} must be an object")
        try:
            identifier = uuid.UUID(part["uuid"])
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise PackError(f"{path}: {label} has a missing or invalid uuid") from error
        if identifier in seen:
            raise PackError(f"{path}: duplicate uuid {identifier}")
        seen.add(identifier)
        version = part.get("version")
        if not is_version(version, format_version):
            raise PackError(f"{path}: {label} has an invalid version {version!r}")


def is_version(value: object, format_version: int) -> bool:
    if format_version == 2:
        return (
            isinstance(value, list)
            and len(value) == 3
            and all(type(part) is int and part >= 0 for part in value)
        )
    return isinstance(value, str) and VERSION_STRING.fullmatch(value) is not None


def png_size(path: Path) -> tuple[int, int]:
    with path.open("rb") as handle:
        data = handle.read(24)
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise PackError(f"invalid PNG: {path}")
    width, height = struct.unpack(">II", data[16:24])
    if width == 0 or height == 0:
        raise PackError(f"invalid PNG dimensions: {path} ({width}x{height})")
    return width, height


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
                parts = name.split("/")
                if parts[-2:-1] == ["font"] and parts[-1].startswith("glyph_"):
                    if size[0] % 16 != 0 or size[1] % 16 != 0:
                        raise PackError(
                            f"glyph sheet dimensions must be divisible by 16: "
                            f"{path} ({size[0]}x{size[1]})"
                        )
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
