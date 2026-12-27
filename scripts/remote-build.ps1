[CmdletBinding()]
param(
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9.-]*\z')][string]$HostName = '127.0.0.1',
    [ValidateRange(1,65535)][int]$Port = 2222,
    [ValidatePattern('^[a-z_][a-z0-9_-]*\z')][string]$UserName = 'alliebuilder',
    [string]$KnownHostsFile = "$HOME/.ssh/known_hosts",
    [string]$IdentityFile,
    [ValidateSet('complete','core','research','laboratory')][string]$Edition = 'complete',
    [string]$BaseIso,
    [string]$BaselineIso,
    [string]$BaselineSha256
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if ($BaseIso -and $BaselineIso) { throw 'Choose one ISO input.' }
if ($BaselineIso -or $BaselineSha256) {
    if (!$BaselineIso -or $BaselineSha256 -notmatch '^[a-f0-9]{64}\z') {
        throw 'Supply both -BaselineIso and a trusted -BaselineSha256.'
    }
    $BaselineSha256 = $BaselineSha256.ToLowerInvariant()
    if ((Get-FileHash -LiteralPath $BaselineIso -Algorithm SHA256).Hash -ne $BaselineSha256) {
        throw 'Baseline SHA-256 mismatch.'
    }
}
if ($BaseIso) {
    $pin = Select-String -LiteralPath "$repo/scripts/allieos-base.sh" -Pattern '^sha=([a-f0-9]{64})$'
    if ((Get-FileHash -LiteralPath $BaseIso -Algorithm SHA256).Hash -ne $pin.Matches[0].Groups[1].Value) {
        throw 'Kubuntu SHA-256 mismatch.'
    }
}
$known = (Resolve-Path -LiteralPath $KnownHostsFile).Path.Replace('\','/')
$options = @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o',"UserKnownHostsFile=$known",
             '-o','ServerAliveInterval=30','-o','ConnectTimeout=15')
if ($IdentityFile) { $options += @('-i',(Resolve-Path -LiteralPath $IdentityFile).Path) }
$target = "$UserName@$HostName"
$stamp = [Guid]::NewGuid().ToString('N')
$work = "allieos-build/work-$stamp"
$temp = Join-Path ([IO.Path]::GetTempPath()) "allieos-$stamp"
$out = Join-Path $repo "build/remote/$stamp"
$stage = Join-Path $temp 'snapshot'
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    $archive = Join-Path $temp 'source.tar.gz'
    $files = & git -C $repo ls-files -co --exclude-standard -- allieos branding config docs scripts tests
    if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate source.' }
    foreach ($file in $files) {
        if ($file -cnotmatch '^(allieos|branding|config|docs|scripts|tests)/[a-zA-Z0-9_./-]+\.(py|sh|in|toml|md|script|plymouth|svg|ps1)$') { continue }
        $src = Join-Path $repo $file
        if (!(Test-Path -LiteralPath $src -PathType Leaf)) { continue }
        if ((Get-Item -LiteralPath $src).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked source: $file" }
        $dest = Join-Path $stage $file
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $dest))
        [IO.File]::WriteAllText($dest,[IO.File]::ReadAllText($src).Replace("`r`n","`n"))
    }
    & tar -czf $archive -C $stage .
    if ($LASTEXITCODE -ne 0) { throw 'Cannot archive source.' }
    Write-Host "VM workspace: $work"
    & ssh -p $Port @options $target "umask 077 && sudo -n true && mkdir -p allieos-build/cache && mkdir $work"
    if ($LASTEXITCODE -ne 0) { throw 'Check SSH host key, authentication and noninteractive sudo on the disposable VM.' }
    & scp -P $Port @options $archive "${target}:$work/source.tar.gz"
    if ($LASTEXITCODE -ne 0) { throw 'Source upload failed.' }
    $upload = $BaseIso
    if ($BaselineIso) {
        & ssh -p $Port @options $target "test -f allieos-build/cache/$BaselineSha256.iso"
        if ($LASTEXITCODE -eq 1) { $upload = $BaselineIso }
        elseif ($LASTEXITCODE -ne 0) { throw 'Could not check VM cache.' }
    }
    if ($upload) {
        & scp -P $Port @options (Resolve-Path -LiteralPath $upload).Path "${target}:$work/upload.iso"
        if ($LASTEXITCODE -ne 0) { throw 'ISO upload failed.' }
    }
    $editionName = $Edition.ToLowerInvariant()
    $command = "cd $work && tar -xzf source.tar.gz && bash scripts/remote-vm.sh $editionName '$BaselineSha256'"
    & ssh -p $Port @options $target $command
    if ($LASTEXITCODE -ne 0) { throw "Build failed in $work." }
    New-Item -ItemType Directory -Path $out | Out-Null
    & scp -P $Port @options "${target}:$work/build/release/*" $out
    if ($LASTEXITCODE -ne 0) { throw "Download failed. Recover files from $work/build/release." }
    $expected = @('allieos.spdx.json','allieos.cdx.json','dpkg.tsv','build-info.txt')
    $isos = @(Get-ChildItem -LiteralPath $out -Filter '*.iso' -File)
    if ($isos.Count -ne 1) { throw 'Expected one ISO.' }
    $expected += $isos[0].Name
    foreach ($line in (Get-Content -LiteralPath "$out/SHA256SUMS")) {
        if ($line -notmatch '^([a-f0-9]{64})  ([a-z0-9._-]+)$' -or $Matches[2] -notin $expected) { throw 'Invalid checksum manifest.' }
        $name = $Matches[2]
        $hash = $Matches[1]
        if ((Get-FileHash -LiteralPath "$out/$name" -Algorithm SHA256).Hash -ne $hash) { throw "Checksum failed for $name." }
        $expected = @($expected | Where-Object { $_ -ne $name })
    }
    if ($expected.Count) { throw "Missing checksums for $expected." }
    Write-Output "Verified release files in $out"
} finally {
    if ((Split-Path -Leaf $temp) -eq "allieos-$stamp") { Remove-Item -LiteralPath $temp -Recurse -Force }
}
