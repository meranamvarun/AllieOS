"""Run Windows orchestration against local SSH/SCP test doubles."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PS = shutil.which("powershell.exe") or shutil.which("pwsh")


@unittest.skipUnless(PS and shutil.which("git") and shutil.which("tar"), "needs PowerShell, Git and tar")
class RemoteBuildTests(unittest.TestCase):
    def test_remote_build(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts").mkdir()
            shutil.copy(ROOT / "scripts/remote-build.ps1", root / "scripts")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / "scripts/sample.sh").write_bytes(b"echo test\r\n")
            (root / "known_hosts").touch()
            (root / "test.iso").write_bytes(b"tiny baseline")
            fixture = r"""
$ErrorActionPreference = 'Stop'
function ssh {
    if ('StrictHostKeyChecking=yes' -notin $args -or '2222' -notin $args) { throw 'unsafe ssh' }
    $global:LASTEXITCODE = 0
    if ($args[-1] -like 'test -f *') { $global:LASTEXITCODE = 1 }
    if ($args[-1] -like 'cd *') {
        if ($args[-1] -notlike "*remote-vm.sh complete '$digest'") { throw 'bad build command' }
        $global:built = $true
    }
}
function scp {
    $global:LASTEXITCODE = 0
    if ($args[-1] -like '*/source.tar.gz') {
        $entries = & tar -tzf $args[-2]
        if ($entries -notcontains './scripts/sample.sh' -or $entries -match 'known_hosts|test.iso') { throw 'snapshot' }
    } elseif ($args[-1] -like '*/upload.iso') {
        $global:uploaded = $true
    } else {
        $dir = $args[-1]
        foreach ($name in @('allieos.spdx.json','allieos.cdx.json','dpkg.tsv','build-info.txt','test.iso')) {
            'data' | Set-Content "$dir/$name"
            $hash = (Get-FileHash "$dir/$name").Hash
            "$hash  $name" | Add-Content "$dir/SHA256SUMS"
        }
        if ($bad) { 'corrupt' | Set-Content "$dir/test.iso" }
    }
}
$bad = $false
$digest = (Get-FileHash test.iso).Hash.ToLowerInvariant()
$params = @{ KnownHostsFile = 'known_hosts'; BaselineIso = 'test.iso'; BaselineSha256 = $digest }
& ./scripts/remote-build.ps1 @params
if (!$global:built -or !$global:uploaded) { throw 'incremental flow skipped' }
$bad = $true
$digest = ''
try {
    & ./scripts/remote-build.ps1 -KnownHostsFile known_hosts
    throw 'accepted tampering'
} catch {
    if ($_.Exception.Message -notlike 'Checksum failed*') { throw }
}
"""
            (root / "mock.ps1").write_text(fixture)
            subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "mock.ps1"],
                           cwd=root, check=True)
