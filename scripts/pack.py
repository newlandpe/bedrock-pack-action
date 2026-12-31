"""Shared logic for locating resource pack files and style overlays."""

from __future__ import annotations

from pathlib import Path

# Only these top-level entries are packaged, so READMEs, scripts and CI files
# never end up in a pack by accident.
PACK_ENTRIES = (
    "manifest.json", "pack_icon.png", "sounds.json", "blocks.json",
    "biomes_client.json", "animation_controllers", "animations", "attachables",
    "biomes", "block_culling", "entity", "fogs", "font", "materials", "models",
    "particles", "render_controllers", "sounds", "subpacks", "texts",
    "textures", "ui",
)
JUNK = {"Thumbs.db", "desktop.ini"}


class PackError(Exception):
    """A problem with the pack or the inputs, reported without a traceback."""


def collect(directory: Path, entries: tuple[str, ...]) -> dict[str, Path]:
    """Map archive names to files for the given top-level entries."""
    files: dict[str, Path] = {}
    for name in entries:
        top = directory / name
        for path in [top, *top.rglob("*")]:
            relative = path.relative_to(directory)
            if any(part.startswith(".") or part in JUNK for part in relative.parts):
                continue
            # A symlink could pull files from outside the repository into the pack.
            if path.is_symlink():
                raise PackError(f"symlinks are not allowed: {path}")
            if path.is_file():
                files[relative.as_posix()] = path
    return files


def variants(root: Path, styles_dir: str, include: list[str]) -> dict[str, dict[str, Path]]:
    """Return the files of the base pack ("") and of every style overlay."""
    if not root.is_dir():
        raise PackError(f"root directory not found: {root}")
    for name in include:
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise PackError(f"include entry must stay inside the pack: {name}")
        if not (root / name).exists():
            raise PackError(f"include entry not found: {name}")

    entries = (*PACK_ENTRIES, *include)
    base = collect(root, entries)
    result = {"": base}
    styles = root / styles_dir if styles_dir else None
    if styles and styles.is_dir():
        for style in sorted(styles.iterdir()):
            if style.is_dir() and not style.name.startswith("."):
                result[style.name] = {**base, **collect(style, entries)}
    return result
