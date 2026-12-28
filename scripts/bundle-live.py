"""Package the current checkout as a single portable AllieOS builder."""

import argparse
import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def is_release_source(name):
    # Developer instructions, hooks and session notes never ship, even if tracked.
    return name not in {"AllieOS-Build.sh", "CLAUDE.md", "AGENTS.md"} and not name.startswith(
        ("harness/", ".githooks/", ".codex/", ".claude/")
    )


def bundle(check=False):
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = set(tracked.decode().strip("\0").split("\0"))
    names = {name for name in names if is_release_source(name) and (ROOT / name).is_file()}
    # Include required new files even in development checkouts before git add.
    names.update(
        {
            "allieos/pathology/access.py",
            "allieos/desktop.py",
            "allieos/plasma.py",
            "allieos/recovery.py",
            "docs/DESKTOP.md",
            "docs/ISO_VALIDATION.md",
            "scripts/install-desktop.sh",
            "scripts/build-live-prompt.sh",
            "branding/live-logo.svg",
            "branding/live-background.svg",
            "scripts/verify-iso.sh",
            "scripts/remote-vm.sh",
            "scripts/remote-build.ps1",
            "tests/test_remote_build.py",
            "scripts/smoke-iso-qemu.sh",
            "tests/test_desktop.py",
            "tests/test_recovery.py",
            "tests/test_image.py",
        }
    )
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
    if check:
        published = (ROOT / "AllieOS-Build.sh").read_text(encoding="utf-8")
        # gzip output can differ across Python and zlib versions. Compare the
        # actual tar stream plus the complete wrapper, including its digest.
        start = "base64 --decode <<'ALLIEOS_ARCHIVE'\n"
        payload = published.split(start, 1)[-1].split("\nALLIEOS_ARCHIVE\n", 1)[0]
        compressed = base64.b64decode(payload)
        expected = template.replace("@SHA256@", hashlib.sha256(compressed).hexdigest())
        if (
            published != expected.replace("@ARCHIVE@", payload)
            or gzip.decompress(compressed) != buffer.getvalue()
        ):
            raise SystemExit(
                "Stale AllieOS-Build.sh. Regenerate it and copy it to the repository root."
            )
        print("Standalone builder matches the checkout.")
        return
    target = ROOT / "build/AllieOS-Build.sh"
    target.parent.mkdir(exist_ok=True)
    target.write_text(script, encoding="utf-8", newline="\n")
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    bundle(parser.parse_args().check)
