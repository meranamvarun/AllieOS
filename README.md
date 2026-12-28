# AllieOS

The first AllieOS release is **0.1.0 — Rainbow Dress**.

AllieOS is an amd64 pathology and laboratory workstation built on Ubuntu 26.04 LTS with KDE Plasma, a live installer and a boot environment. It adds six professional profiles, a local pathology workflow and microscopy tools.

> **Clinical safety:** AllieOS is not a medical device and is not validated for diagnosis. Applications must be independently validated before clinical use. Never use real patient data in development or demonstrations.

The x86_64 ISO recipe is experimental. A successful build, offline installation and hardware validation are still required before release. Use a disposable VM and synthetic data.

## Try the role manager

Python 3.11 or newer is required.

```bash
python3 -m allieos.cli list
python3 -m allieos.cli show pathology-lab
python3 -m allieos.cli apply pathology-lab scientist --dry-run
```

The default Complete ISO preinstalls all six profiles. The pathology profile builds [Micro-Manager](docs/third-party/micro-manager.md) and configures [Orthanc](docs/third-party/pathology-platform.md). Hardware-specific drivers require separate installation and validation. The engineering profile uses OpenSCAD and LibreCAD, and the student profile uses Mnemosyne for flashcards.

### Install on an existing Ubuntu 26.04 LTS amd64 system

Use a reviewed checkout with Ubuntu's Universe repository enabled. The installer offers to install the KDE Plasma desktop if it is absent. Choose Plasma at login. The profile command runs APT and registered installers as root. Internet access is required for initial setup.

```bash
sudo apt-get update
sudo bash scripts/install-allieos.sh
sudo alliectl apply pathology-lab scientist
sudo systemctl start allie-orthanc
```

Use Ubuntu's update tools for system packages. The pinned Micro-Manager build and Orthanc image have separate update procedures. Existing Arch installations require a fresh install on a separate disk or VM. Back up data before replacing any installation.

## Desktop and image editions

[AllieOS Welcome and Control Center](docs/DESKTOP.md) opens on first login.
Review a profile, check the local services, open Discover or back up settings
and the pathology database. [Try the synthetic worklist, accounts and recovery
drill](docs/PATHOLOGY_SYSTEM.md#try-the-worklist-with-named-accounts).

| Edition | Preinstalled roles |
| --- | --- |
| complete | All six roles, Micro-Manager and pathology platform |
| laboratory | Clinician, pathology lab and technician, including both external components |
| research | Scientist and engineer |
| core | KDE and shared AllieOS desktop tools only |

All images keep the six role definitions. Choose a smaller image with
`ALLIEOS_EDITION=laboratory bash AllieOS-Build.sh` or
`sudo env ALLIEOS_EDITION=research bash scripts/build-image.sh`.
Use `python3 -m allieos.cli packages --edition core` to preview packages.
Additional profiles require network access. APT resolves current versions.
For repeat builds, set `ALLIEOS_EXPECTED_INVENTORY` on the direct builder to a
separate, reviewed copy of a prior dpkg.tsv. A difference stops publication.
Keep a separate release directory copy for each build. The normal output
directory always represents the latest build.

## Single-script AllieOS build

Copy only [AllieOS-Build.sh](AllieOS-Build.sh) to a separate writable drive with at least 100 GiB free. Use ext4 or exFAT. Boot an amd64 Ubuntu desktop live USB (26.04 or 24.04), connect to the internet and open a terminal in the folder containing the script.

```bash
bash AllieOS-Build.sh
```

The builder requests sudo, installs tools in the live session and creates an 80 GiB temporary ext4 filesystem inside a file. It does not partition drives. Leave the terminal open and the computer plugged in. A new dated AllieOS folder contains the build log, source snapshot and, on success, the ISO, package inventory, SBOMs and checksums. The temporary file is removed after unmounting. Each retry starts a fresh build. Use a trusted drive and disconnect unrelated storage. Privileged third-party builds run on the live host in a chroot, which is not a security sandbox.

Place the verified `allieos-base-26.04.1-amd64.iso` beside the script to reuse a download. To regenerate the script from a development checkout, run `python3 scripts/bundle-live.py`. The regenerated script is saved under `build/`. Copy it to the repository root before publishing a new version. The bundle excludes the generated script itself. Check synchronization with `python3 scripts/bundle-live.py --check`. Check the package without root using `bash build/AllieOS-Build.sh --verify`.

## Build the image

Use a disposable Ubuntu 26.04 amd64 VM with network access and ample disk space. The build uses root privileges for mounts and a chroot, including third-party builds. Only run trusted code. From the repository root run

```bash
sudo apt-get update
sudo apt-get install curl xorriso squashfs-tools python3 util-linux 3cpio cpio zstd
bash scripts/validate-packages.sh
sudo bash scripts/build-image.sh
```

### Remote builds from Windows

Use a disposable Ubuntu Server 26.04 amd64 VM with internet access. Plan for at least 100 GiB free in the guest and space on Windows for the download. Forward only host loopback port 2222 to guest SSH port 22. The defaults assume an `alliebuilder` account with SSH key authentication and noninteractive sudo. This account can run arbitrary code as root. Use a dedicated VM without personal files or shared host directories. Keep private keys on Windows. Verify the SSH host key against the VM console before trusting it.

Install the dependencies once inside the VM, with Ubuntu Universe enabled.

```bash
sudo apt-get update
sudo apt-get install ca-certificates curl xorriso squashfs-tools python3 util-linux 3cpio cpio zstd
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

From the Windows repository root, check the host key on first connection and run a clean Complete build.

```powershell
ssh -p 2222 alliebuilder@127.0.0.1 'sudo -n true'
.\scripts\remote-build.ps1
```

Override `-HostName`, `-Port`, `-UserName`, `-IdentityFile`, `-KnownHostsFile` or `-Edition` as needed. The runner sends current source files, including eligible untracked files in the source directories. Review these before running. The VM caches the pinned Kubuntu ISO under `~/allieos-build/cache/`. Supply `-BaseIso <path>` to seed it from a local Kubuntu download. The remote build removes its temporary filesystem after exit. Each run retains a separate VM workspace under `~/allieos-build/work-*/` for recovery. Remove old workspaces after verifying your downloads to reclaim space. Keep the cache.

### Incremental development builds

Use a trusted AllieOS 0.1.0 ISO from the same edition. Set `$trustedSha256` to its 64-character digest from a trusted prior build record. A hash computed from an unknown file cannot establish its origin. The builder executes the supplied filesystem as root.

```powershell
.\scripts\remote-build.ps1 -BaselineIso .\allieos-rainbow-dress-0.1.0-amd64.iso -BaselineSha256 $trustedSha256
```

For a direct build from a Linux checkout use the same digest and an absolute ISO path.

```bash
sudo env ALLIEOS_BASELINE_ISO=/path/to/trusted.iso ALLIEOS_BASELINE_SHA256="$trusted_sha256" bash scripts/build-image.sh
```

Incremental builds skip the Kubuntu download. The VM caches the baseline by digest and checks it again before extraction. The builder checks AllieOS identity and edition, refreshes APT, reapplies the current profile and installers, then recompresses and verifies the whole image. A legacy image without an edition marker must contain Micro-Manager, the pathology launcher and KiCad to qualify as Complete. Unexpected input stops the build. Package downloads and internet access may still be required. Previously installed files and packages can remain. Use a clean build for removals, edition changes and releases.

The runner verifies the ISO, package inventory, both SBOMs and `build-info.txt` against `SHA256SUMS` under `build/remote/<run-id>/`. The build record includes the edition, mode and input digest. Incremental outputs end in `-incremental.iso`. Keep a separate copy of the baseline outside the output directory.

### Validate the result

Follow [ISO verification and offline QEMU checks](docs/ISO_VALIDATION.md) before publishing. The builder verifies the pinned AllieOS base desktop image, extracts its live filesystem, installs all profiles and external components, and repacks it with the boot layout. APT resolves current versions at build time. The base ISO and working directories remain under `build/`. AllieOS installs its wallpaper under `/usr/share/backgrounds/allieos` and writes `/etc/allieos-release`.

Find the ISO in `build/live/` and the dpkg inventory, SPDX and CycloneDX SBOMs, and checksums in `build/release/`. Test the live Plasma session, install to a blank virtual disk without networking, then reboot offline. Verify `alliectl list`, both application launchers and the archive service.

```bash
python3 -m allieos.cli release-metadata --edition complete --output-dir build/release \
  --dpkg-inventory build/release/dpkg.tsv --artifact build/live/allieos-rainbow-dress-0.1.0-amd64.iso
```

The SBOMs cover role packages and named external components. Omitting the tab-separated dpkg inventory produces unversioned package entries. The image build fails if a declared package is missing.

## Develop

The [developer harness](harness/README.md) checks the project guide, edition
definitions, installer registrations, tests and standalone builder. Run
`python3 harness/harness.py verify` or `.\harness\run.cmd verify` on Windows.
Use `status` for a quick readiness check. Local session reviews stay out of Git
and the live image.

```bash
python3 -m unittest discover -s tests -v
python3 -m allieos.cli list
bash ./scripts/validate-packages.sh   # on an Ubuntu 26.04 system after apt-get update
```

See [the product and delivery plan](docs/PROJECT_PLAN.md), [architecture decisions](docs/ARCHITECTURE.md), and [security policy](SECURITY.md).

### Use the bundled pathology workflow

On the ISO, open **AllieOS Pathology** from the application menu. The workflow
service and bundled Orthanc archive stay on loopback by default. Use synthetic
data only until an institution validates its deployment.

During source development, run:

```bash
python3 -m allieos.pathology.server --database ./evaluation-pathology.db
```

See [the complete workflow, API, image integration, license matrix, and
production gaps](docs/PATHOLOGY_SYSTEM.md) and the [bundled archive provenance,
security boundary, update ownership, and removal procedure](docs/third-party/pathology-platform.md).

## License

GPL-3.0-only. See [LICENSE](LICENSE).
