from pathlib import Path
import unittest
import xml.etree.ElementTree as ElementTree


ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "branding" / "plymouth" / "allieos"


class BrandingTests(unittest.TestCase):
    def test_image_removes_kubuntu_links_from_new_accounts(self):
        script = (ROOT / "scripts/provision-root.sh").read_text(encoding="utf-8")
        for name in ("org.kfocus.web.howtos", "org.kubuntu.web.home"):
            self.assertIn(f"/etc/skel/Desktop/{name}.desktop", script)
        self.assertNotIn("/etc/skel/Desktop/*", script)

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

    def test_live_prompt_assets(self):
        for name in ("live-logo", "live-background"):
            ElementTree.parse(ROOT / "branding" / f"{name}.svg")
        self.assertIn("build-live-prompt.sh", (ROOT / "scripts/provision-root.sh").read_text())

    def test_image_sets_allieos_identity_and_boot_branding(self):
        script = (ROOT / "scripts" / "install-allieos.sh").read_text(encoding="utf-8")
        self.assertIn("apt-get install --no-remove", script)
        self.assertIn("branding/allieos-wallpaper.svg", script)
        self.assertIn("a pathology and laboratory workstation", script)
        self.assertIn("offline-capable archive", script)
        self.assertIn("source /etc/os-release", script)
        self.assertIn('NAME="AllieOS"', script)
        self.assertIn("Theme=allieos", script)

        builder = (ROOT / "scripts" / "build-image.sh").read_text(encoding="utf-8")
        self.assertIn("AllieOS/g", builder)


if __name__ == "__main__":
    unittest.main()
