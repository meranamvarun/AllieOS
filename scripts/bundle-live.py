"""Package the current checkout as a single portable AllieOS builder."""

import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def bundle():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = set(tracked.decode().strip("\0").split("\0"))
    names.discard("AllieOS-Build.sh")
    names = {name for name in names if (ROOT / name).is_file()}
    names.update({"scripts/allieos-base.sh", "scripts/live-build.sh.in", "scripts/bundle-live.py"})
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name in sorted(names):
            path = ROOT / name
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Expected source file: {name}")
            content = path.read_bytes().replace(b"\r\n", b"\n")
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mode = 0o755 if name.endswith(".sh") else 0o644
            archive.addfile(info, io.BytesIO(content))
    data = gzip.compress(buffer.getvalue(), mtime=0)
    template = (ROOT / "scripts/live-build.sh.in").read_text(encoding="utf-8")
    script = template.replace("@SHA256@", hashlib.sha256(data).hexdigest())
    script = script.replace("@ARCHIVE@", base64.encodebytes(data).decode().strip())
    target = ROOT / "build/AllieOS-Build.sh"
    target.parent.mkdir(exist_ok=True)
    target.write_text(script, encoding="utf-8", newline="\n")
    print(target)


if __name__ == "__main__":
    bundle()
