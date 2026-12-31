from helpers import PackTestCase, png

from pack import PackError
from validate import validate


class ValidateTest(PackTestCase):
    def check(self, **options: str) -> None:
        validate(self.root, "styles", [], **options)

    def test_accepts_valid_pack_with_commented_json(self) -> None:
        self.write("ui/a.json", b'// note\n{"url": "http://x" /* note */}')
        self.check(image_sizes="textures/icons/*=16x16")

    def test_rejects_invalid_json(self) -> None:
        self.write("ui/a.json", b"{")
        with self.assertRaises(PackError):
            self.check()

    def test_rejects_wrong_size_in_style(self) -> None:
        self.write("styles/big/textures/icons/a.png", png(32, 32))
        with self.assertRaises(PackError):
            self.check(image_sizes="textures/icons/*=16x16")

    def test_rejects_rule_matching_nothing(self) -> None:
        with self.assertRaises(PackError):
            self.check(image_sizes="textures/typo/*=16x16")
