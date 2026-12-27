# CLAUDE.md

## Project purpose

The shining path is the ISO: core workflows and their reviewed open-source
dependencies must be present in the image and usable offline after installation,
not left as a bring-your-own-service exercise. The intended packaging philosophy
is the "Kali Linux of pathology."

AllieOS is a complete, prebundled pathology and laboratory workstation based on Ubuntu 26.04 LTS. It serves pathology, microscopy, laboratory work, biomedical engineering, education, and research workflows.

AllieOS is not a medical device and is not validated for diagnosis. Do not claim that bundled software is suitable for regulated clinical use. Never add real patient data to source, tests, examples, logs, or images.

## Current product model

- The default Complete ISO contains the union of packages from all six profiles.
- Profiles organize tools by workflow and reproduce the same setup on an existing Ubuntu installation; they are not download gates for the ISO.
- The six profiles are `clinician`, `pathology-lab`, `medical-student`, `scientist`, `engineer`, and `technician`.
- `alliectl` lists, inspects, combines, and applies profiles.
- Micro-Manager 2.0.3 is built from pinned source inside the live-image chroot and is preinstalled in the Complete and Laboratory editions.
- Micro-Manager remains an external component of the `pathology-lab` profile so that `alliectl apply pathology-lab` can install it on regular Ubuntu systems.
- The pathology workflow service and containerized Orthanc, DICOMweb, GDCM, and WSI support are bundled in Complete and Laboratory. They remain loopback-only until a deploying institution configures and validates remote access.
- Release metadata includes SPDX and CycloneDX SBOMs plus SHA-256 checksums.

Core includes the shared desktop. Research adds scientist and engineer. Laboratory adds clinician, pathology-lab and technician. All editions retain the six profile definitions.

@harness/PLAYBOOK.md

## Important paths

- `config/profiles/*.toml`: profile definitions and Ubuntu package lists.
- `allieos/profiles.py`: profile loading, validation, and deterministic resolution.
- `allieos/cli.py`: `alliectl` commands and registered external-component installers.
- `allieos/release.py`: SPDX, CycloneDX, and checksum generation.
- `scripts/build-image.sh`: AllieOS image builder. It resolves the selected edition and runs its registered installers.
- `scripts/install-micromanager.sh`: pinned, idempotent Micro-Manager source installer and desktop integration.
- `scripts/install-pathology-platform.sh`: local workflow service, desktop launcher, user service, and Orthanc safety configuration.
- `allieos/pathology/`: patient, case, specimen, slide, report, lookup, and audit workflow.
- `docs/third-party/micro-manager.md`: provenance, licensing, sandbox decision, update ownership, and removal procedure.
- `docs/third-party/pathology-platform.md`: Orthanc-stack provenance, licensing, isolation, update ownership, and removal procedure.
- `harness/README.md`: portable checks, local session reviews and developer workflow.
- `tests/`: unit and CLI coverage.

## Development commands

Run from the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 -m allieos.cli list
python3 -m allieos.cli packages
python3 -m allieos.cli show pathology-lab
python3 -m allieos.cli apply pathology-lab scientist --dry-run
```

On an updated Ubuntu 26.04 system, run `bash scripts/validate-packages.sh`. Build with `sudo bash scripts/build-image.sh` in a disposable x86_64 Linux VM with Python, curl, xorriso, util-linux and squashfs-tools. See README.md.

The image is written below `build/live/`; release metadata is written below `build/release/`.

## Change requirements

- Keep package lists deterministic, duplicate-free, and available in the configured Ubuntu 26.04 LTS repositories.
- When adding a package to a profile, remember that it will also be installed in the ISO.
- Do not add arbitrary executable hooks to profile TOML. External components require a named, reviewed installer registered in `alliectl`.
- Pin third-party sources and verify them by checksum, signature, immutable revision, or an appropriate combination.
- Record third-party provenance, license information, update ownership, sandbox decisions, and removal instructions.
- Add external components to both SPDX and CycloneDX output.
- Preserve the Micro-Manager desktop launcher and command-line entry point.
- Preserve the bundled pathology workflow, its desktop launcher, and the local-only Orthanc archive boundary.
- Keep hardware-specific microscope and camera drivers separate unless their redistribution terms and hardware support have been reviewed.
- Update tests and documentation with behavior changes.

## Verification expectations

Run the unit suite and `git diff --check` for every code change. Changes to the live-image recipe or source installer also require Ubuntu package and AllieOS builder CI validation. A successful Windows unit run does not prove that the Linux ISO or Micro-Manager source build succeeds.
