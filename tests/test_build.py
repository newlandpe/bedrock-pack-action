import json
import os
import zipfile

from helpers import PackTestCase, png

from build import build
from pack import PackError


class BuildTest(PackTestCase):
    def run_build(self, out: str = "build") -> None:
        build("demo", self.root, self.root / out, "styles", [])

    def test_is_reproducible_and_skips_other_files(self) -> None:
        self.write("README.md", b"not packaged")
        self.write("textures/.DS_Store", b"junk")
        self.run_build()
        os.utime(self.root / "textures/icons/a.png", (0, 0))
        self.run_build("again")
        first = self.root / "build/demo.mcpack"
        self.assertEqual(first.read_bytes(), (self.root / "again/demo.mcpack").read_bytes())
        with zipfile.ZipFile(first) as archive:
            self.assertEqual(["manifest.json", "textures/icons/a.png"], archive.namelist())

    def test_style_overrides_files_and_gets_new_uuids(self) -> None:
        self.write("styles/dark/textures/icons/a.png", png(32, 32))
        self.run_build()
        with zipfile.ZipFile(self.root / "build/demo.mcpack") as base:
            with zipfile.ZipFile(self.root / "build/demo-dark.mcpack") as dark:
                self.assertEqual(png(32, 32), dark.read("textures/icons/a.png"))
                before = json.loads(base.read("manifest.json"))["header"]["uuid"]
                after = json.loads(dark.read("manifest.json"))["header"]["uuid"]
        self.assertNotEqual(before, after)

    def test_rejects_symlinks(self) -> None:
        (self.root / "textures/link.png").symlink_to(self.root / "manifest.json")
        with self.assertRaises(PackError):
            self.run_build()

    def test_rejects_name_with_path(self) -> None:
        with self.assertRaises(PackError):
            build("../demo", self.root, self.root / "build", "styles", [])
