# AllieOS

The first AllieOS release is **0.1.0 — Rainbow Dress**.

AllieOS layers a pathology and laboratory workstation on [Omarchy 4](https://omarchy.org/). Omarchy supplies Arch Linux, Hyprland, the installer, boot experience and system updates. AllieOS adds six professional profiles, a local pathology workflow and microscopy tools.

> **Clinical safety:** AllieOS is not a medical device and is not validated for diagnosis. Applications must be independently validated before clinical use. Never use real patient data in development or demonstrations.

The x86_64 ISO recipe is experimental. A successful build, offline installation and hardware validation are still required before release. Use a disposable VM and synthetic data.

## Try the role manager

Python 3.11 or newer is required.

```bash
python3 -m allieos.cli list
python3 -m allieos.cli show pathology-lab
python3 -m allieos.cli apply pathology-lab scientist --dry-run
```

On AllieOS, update through Omarchy first, then run `sudo alliectl apply pathology-lab scientist`. Pacman uses the configured repositories without refreshing just the package databases. The ISO recipe preinstalls the union of all profiles. The pathology profile also builds [Micro-Manager](docs/third-party/micro-manager.md) and configures [Orthanc](docs/third-party/pathology-platform.md). Hardware-specific drivers require separate installation and validation.

To add the tools to an existing Omarchy 4 installation, run the following from a reviewed checkout. Applying profiles installs system packages and runs the named component installers as root.

```bash
sudo bash scripts/install-allieos.sh
sudo alliectl apply pathology-lab scientist
sudo systemctl start allie-orthanc
```

## Build the image

Use a disposable x86_64 Linux VM with Bash, Git, Python 3.11+, Docker Engine, Skopeo, network access and ample disk space for the mirror, uncompressed root and ISO. The [upstream builder](https://github.com/omacom/omarchy-iso) runs a privileged Docker container. Run from the repository root as a regular user.

```bash
bash scripts/build-image.sh
```

The script fetches a pinned Omarchy ISO revision, extends its stable package list and provisions the target filesystem before compression. The upstream boot splash stays active. AllieOS adds a wallpaper under `/usr/share/backgrounds/allieos` and records its version in `/etc/allieos-release`.

Find the ISO in `build/live/` and SPDX, CycloneDX, the package inventory and SHA-256 checksums in `build/release/`. Each run also leaves a fresh builder checkout under `build/omarchy.*`. Test the live session and install to a blank virtual disk. Reboot offline and verify `alliectl list`, both application launchers and the archive service.

```bash
python3 -m allieos.cli release-metadata --output-dir build/release \
  --pacman-inventory build/release/pacman.tsv --artifact build/live/allieos-rainbow-dress-0.1.0-x86_64.iso
```

The SBOMs cover role packages and named external components. Omitting the tab-separated pacman inventory produces unversioned package entries. The image build fails if a declared package is missing.

## Develop

```bash
python3 -m unittest discover -s tests -v
python3 -m allieos.cli list
bash ./scripts/validate-packages.sh   # on an updated Omarchy system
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
