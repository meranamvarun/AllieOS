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
    def test_branded_configs_have_fresh_checksums(self):
        builder = (ROOT / "scripts/build-image.sh").read_text()
        stage = builder[
            builder.index("boot_args=()") : builder.index(
                'xorriso -indev "build/$base" -outdev'
            )
        ]
        with tempfile.TemporaryDirectory() as directory:
            fixture = """
set -euo pipefail
work=$PWD
base=fixture.iso
mkdir casper
echo new > casper/filesystem.squashfs
echo retained > other
md5sum ./other > original.md5
for item in boot/grub/grub.cfg EFI/BOOT/grub.cfg casper/filesystem.squashfs boot/grub/i386-pc/eltorito.img; do
  echo "00000000000000000000000000000000  ./$item" >> original.md5
done
xorriso() {
  [[ $6 != /EFI/BOOT/GRUB.CFG ]] || return 1
  echo 'Try Kubuntu' > "$7"
}
"""
            assertions = """
grep -q 'Try AllieOS' boot/grub/grub.cfg
grep -q ALLIEOS_GRUB_READY boot/grub/grub.cfg
test "$(wc -l < md5sum.txt)" -eq 4
md5sum --strict --check md5sum.txt
"""
            subprocess.run(
                [BASH, "-c", fixture + stage + assertions],
                cwd=directory,
                check=True,
                stdout=subprocess.PIPE,
            )
