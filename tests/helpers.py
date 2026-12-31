"""Create throwaway resource packs for tests."""

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def png(width: int = 16, height: int = 16) -> bytes:
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" + struct.pack(">II", width, height)


MANIFEST = {
    "format_version": 2,
    "header": {
        "name": "Test",
        "description": "Test resource pack",
        "uuid": "6a98b4cb-9c1a-4683-8e0b-7ccab78e9b6d",
        "version": [1, 0, 0],
        "min_engine_version": [1, 21, 0],
    },
    "modules": [{"type": "resources", "uuid": "bf1a7db9-719d-4c8a-a18e-d37f678eb299", "version": [1, 0, 0]}],
}


class PackTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.write("manifest.json", json.dumps(MANIFEST).encode())
        self.write("textures/icons/a.png", png())

    def write(self, name: str, data: bytes) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path
