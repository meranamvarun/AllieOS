from pathlib import Path
import unittest
import xml.etree.ElementTree as ElementTree


ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "branding" / "plymouth" / "allieos"


class BrandingTests(unittest.TestCase):
    def test_plymouth_theme_references_existing_sources(self):
        descriptor = (THEME / "allieos.plymouth").read_text(encoding="utf-8")
        script = (THEME / "allieos.script").read_text(encoding="utf-8")

        self.assertIn("ModuleName=script", descriptor)
        self.assertIn("Plymouth.SetRefreshFunction", script)
        self.assertIn("RAINBOW DRESS", script)
        self.assertIn(
            "Rainbow Dress",
            (ROOT / "branding" / "allieos-wallpaper.svg").read_text(encoding="utf-8"),
        )
        for asset in ("field", "cell", "nucleus", "focus-ring", "scan-line"):
            source = THEME / f"{asset}.svg"
            self.assertTrue(source.is_file())
            ElementTree.parse(source)
            self.assertIn(f'Image("{asset}.png")', script)

    def test_image_preserves_ubuntu_identity(self):
        script = (ROOT / "scripts" / "install-allieos.sh").read_text(encoding="utf-8")
        self.assertIn("kubuntu-desktop", script)
        self.assertIn("branding/allieos-wallpaper.svg", script)
        self.assertIn("AllieOS 0.1.0 (Rainbow Dress) on Ubuntu 26.04 LTS with KDE Plasma", script)
        self.assertIn("source /etc/os-release", script)
        self.assertNotIn("> /etc/os-release", script)


if __name__ == "__main__":
    unittest.main()
