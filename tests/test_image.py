"""Run the builder's real GRUB and checksum stage without a mount or root."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash") if os.name != "nt" else "C:/Program Files/Git/bin/bash.exe"


class ImageTests(unittest.TestCase):
    @unittest.skipUnless(BASH and Path(BASH).is_file(), "requires bash and coreutils")
    def test_live_prompt_preserves_qt_widget_names(self):
        recipe = (ROOT / "scripts/build-live-prompt.sh").read_text()
        stage = recipe[recipe.index("sed -i"):recipe.index("rsvg-convert")]
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory) / "src"
            (src / "translations").mkdir(parents=True)
            ui = src / "installerprompt.ui"
            ui.write_text(
                '<widget name="tryKubuntu">\n<string>  Try Kubuntu</string>\n'
                '<widget name="installKubuntu">\n<string>  Install Kubuntu</string>\n'
            )
            translation = src / "translations/fr.ts"
            translation.write_text("<translation>Installer Kubuntu</translation>")
            subprocess.run([BASH, "-ec", stage], cwd=directory, check=True)
            self.assertIn('name="tryKubuntu"', ui.read_text())
            self.assertIn('name="installKubuntu"', ui.read_text())
            self.assertIn("Installer AllieOS", translation.read_text())
    @unittest.skipUnless(BASH and Path(BASH).is_file(), "requires bash and coreutils")
    def test_branded_configs_have_fresh_checksums(self):
        builder = (ROOT / "scripts/build-image.sh").read_text()
        stage = builder[
            builder.index("boot_args=()") : builder.index(
                'xorriso -indev "$input" -outdev'
            )
        ]
        with tempfile.TemporaryDirectory() as directory:
            fixture = """
set -euo pipefail
work=$PWD
input=fixture.iso
mkdir -p casper
echo new > casper/filesystem.squashfs
echo branded > casper/initrd
echo retained > other
md5sum ./other > original.md5
for item in boot/grub/grub.cfg EFI/BOOT/grub.cfg casper/filesystem.squashfs casper/initrd boot/grub/i386-pc/eltorito.img; do
  echo "00000000000000000000000000000000  ./$item" >> original.md5
done
xorriso() {
  [[ $6 != /EFI/BOOT/GRUB.CFG ]] || return 1
  if [[ -f "$7" ]]; then return 0; fi
  echo 'Try Kubuntu' > "$7"
}
"""
            assertions = """
grep -q 'Try AllieOS' boot/grub/grub.cfg
test "$(grep -c ALLIEOS_GRUB_READY boot/grub/grub.cfg)" = 1
test "$(wc -l < md5sum.txt)" -eq 5
grep -Fqx "$(md5sum ./casper/initrd)" md5sum.txt
[[ ${boot_args[2]} == /casper/initrd ]]
md5sum --strict --check md5sum.txt
"""
            subprocess.run(
                [BASH, "-c", fixture + stage + assertions + stage + assertions],
                cwd=directory,
                check=True,
                stdout=subprocess.PIPE,
            )

    @unittest.skipUnless(BASH and Path(BASH).is_file(), "requires bash and coreutils")
    def test_input_digest_and_edition(self):
        functions = (ROOT / "scripts/allieos-base.sh").read_text()
        fixture = r"""
set -euo pipefail
fetch_base_iso() { [[ $1 == build ]]; }
unset ALLIEOS_BASELINE_ISO ALLIEOS_BASELINE_SHA256
select_build_input
[[ $mode == clean && $input == "build/$base" ]]
fetch_base_iso() { exit 90; }
ALLIEOS_BASELINE_ISO='old image.iso'
echo fixture > "$ALLIEOS_BASELINE_ISO"
if select_build_input; then exit 91; fi
ALLIEOS_BASELINE_SHA256=$sha
if select_build_input; then exit 92; fi
ALLIEOS_BASELINE_SHA256=$(sha256sum < "$ALLIEOS_BASELINE_ISO" | cut -d' ' -f1)
select_build_input
[[ $mode == incremental && $input -ef $ALLIEOS_BASELINE_ISO ]]
mkdir -p tree/{etc,usr/local/bin,usr/bin}
echo 'VERSION_ID="26.04"' > tree/etc/os-release
if check_baseline_root tree complete; then exit 93; fi
echo 'AllieOS 0.1.0 (Rainbow Dress)' > tree/etc/allieos-release
for tool in local/bin/{alliectl,micromanager,allie-pathology} bin/kicad; do
  echo '#!/bin/sh' > "tree/usr/$tool"
  chmod +x "tree/usr/$tool"
done
check_baseline_root tree complete
if check_baseline_root tree research; then exit 94; fi
echo laboratory > tree/etc/allieos-edition
check_baseline_root tree laboratory
if check_baseline_root tree complete; then exit 95; fi
"""
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run([BASH, "-c", functions + fixture], cwd=directory, check=True)
