from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from allieos.cli import main
from allieos import __codename__, __version__


PROFILE_DIR = Path(__file__).resolve().parents[1] / "config" / "profiles"
ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["--profile-dir", str(PROFILE_DIR), *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_list(self):
        code, output, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertIn("pathology-lab", output)
        self.assertIn("scientist", output)

    def test_release_identity(self):
        self.assertEqual(__version__, "0.1.0")
        self.assertEqual(__codename__, "Rainbow Dress")

    def test_packages_lists_every_profile_package_once(self):
        code, output, error = self.run_cli("packages")
        self.assertEqual((code, error), (0, ""))
        packages = output.splitlines()
        self.assertEqual(packages, sorted(set(packages)))
        self.assertIn("dcmtk", packages)
        self.assertIn("jupyter-notebook", packages)
        self.assertIn("kicad", packages)
        self.assertIn("openslide-tools", packages)
        self.assertIn("wireshark", packages)

    def test_combined_dry_run_is_deduplicated(self):
        code, output, _ = self.run_cli("apply", "clinician", "pathology-lab", "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(output.split().count("dcmtk"), 1)
        self.assertTrue(output.startswith("apt-get install --no-remove --"))
        self.assertEqual(output.count("install-micromanager.sh"), 1)

    def test_show_lists_external_components(self):
        code, output, error = self.run_cli("show", "pathology-lab")
        self.assertEqual((code, error), (0, ""))
        self.assertIn("External components:", output)
        self.assertIn("micro-manager", output)

    def test_live_image_preinstalls_micro_manager(self):
        recipe = (ROOT / "scripts" / "provision-root.sh").read_text(encoding="utf-8")
        installer = (ROOT / "scripts" / "install-micromanager.sh").read_text(encoding="utf-8")
        self.assertIn("/usr/libexec/allieos/install-micromanager.sh", recipe)
        self.assertIn("org.micro-manager.MicroManager.desktop", installer)
        self.assertIn("source /etc/os-release", installer)

    def test_live_image_preinstalls_pathology_platform(self):
        recipe = (ROOT / "scripts" / "provision-root.sh").read_text(encoding="utf-8")
        installer = (ROOT / "scripts" / "install-pathology-platform.sh").read_text(encoding="utf-8")
        self.assertIn("/usr/libexec/allieos/install-pathology-platform.sh", recipe)
        self.assertIn("allie-pathology.service", installer)
        self.assertIn("org.allieos.Pathology.desktop", installer)
        self.assertIn("127.0.0.1:8042:8042", installer)
        self.assertIn("127.0.0.1:4242:4242", installer)
        self.assertIn("--pull=never", installer)
        self.assertIn("source /etc/os-release", installer)

    def test_apply_rejects_linux_without_ubuntu(self):
        with patch("allieos.cli.platform.system", return_value="Linux"), \
             patch("allieos.cli.subprocess.run") as run, \
             patch("allieos.cli.platform.machine", return_value="x86_64"), \
             patch("allieos.cli.platform.freedesktop_os_release", return_value={"ID": "debian"}):
            code, _, error = self.run_cli("apply", "clinician")
        self.assertEqual(code, 2)
        self.assertIn("Ubuntu", error)
        run.assert_not_called()

    def test_apply_rejects_unsupported_ubuntu_targets(self):
        for version, machine in (("24.04", "x86_64"), ("26.04", "aarch64")):
            with (
                self.subTest(version=version, machine=machine),
                patch("allieos.cli.platform.system", return_value="Linux"),
                patch("allieos.cli.platform.machine", return_value=machine),
                patch("allieos.cli.platform.freedesktop_os_release",
                      return_value={"ID": "ubuntu", "VERSION_ID": version}),
                patch("allieos.cli.subprocess.run") as run,
            ):
                code, _, error = self.run_cli("apply", "clinician")
                self.assertEqual(code, 2)
                self.assertIn("Ubuntu 26.04", error)
                run.assert_not_called()

    def test_apply_uses_one_apt_transaction(self):
        with patch("allieos.cli.platform.system", return_value="Linux"), \
             patch("allieos.cli.platform.machine", return_value="x86_64"), \
             patch("allieos.cli.platform.freedesktop_os_release", return_value={"ID": "ubuntu", "VERSION_ID": "26.04"}), \
             patch("allieos.cli.os.geteuid", create=True, return_value=0), \
             patch("allieos.cli._write_state") as state, \
             patch("allieos.cli.subprocess.run") as run:
            code, _, error = self.run_cli("apply", "clinician")
        self.assertEqual((code, error), (0, ""))
        run.assert_called_once_with(
            ["apt-get", "install", "--no-remove", "--", "dcmtk", "libreoffice", "remmina"],
            check=True,
        )
        state.assert_called_once()

    def test_image_editions(self):
        for name in ("core", "laboratory", "research", "complete"):
            code, output, error = self.run_cli("packages", "--edition", name)
            self.assertEqual((code, error), (0, ""))
            packages = output.splitlines()
            self.assertIn("python3-pyside6.qtwidgets", packages)
            self.assertEqual("kicad" in packages, name in ("research", "complete"))
            self.assertEqual("openslide-tools" in packages, name in ("laboratory", "complete"))
            code, output, error = self.run_cli("components", "--edition", name)
            self.assertEqual((code, error), (0, ""))
            self.assertEqual(output.splitlines(), ["micro-manager", "pathology-platform"]
                             if name in ("laboratory", "complete") else [])

    def test_unknown_profile(self):
        code, _, error = self.run_cli("show", "unknown")
        self.assertEqual(code, 2)
        self.assertIn("unknown profile", error)

    def test_release_metadata_command(self):
        with tempfile.TemporaryDirectory() as directory:
            code, output, error = self.run_cli(
                "release-metadata", "--output-dir", directory, "--source-date-epoch", "0"
            )
            self.assertEqual((code, error), (0, ""))
            self.assertIn("allieos.spdx.json", output)
            self.assertTrue((Path(directory) / "SHA256SUMS").is_file())


if __name__ == "__main__":
    unittest.main()
