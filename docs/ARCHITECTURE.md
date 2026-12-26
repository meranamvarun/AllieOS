# Architecture

AllieOS is a thin, auditable layer over Kubuntu 26.04 LTS.

```text
Kubuntu (Ubuntu 26.04 LTS + KDE Plasma)
        |
        +-- Kubuntu desktop defaults
        +-- AllieOS branding
        +-- alliectl role resolver
                |
                +-- clinician
                +-- pathology-lab
                +-- medical-student
                +-- scientist
                +-- engineer
                +-- technician
```

Profiles are TOML data under `config/profiles`. `alliectl` validates them, combines selected profiles, removes duplicates, and delegates installation to APT. Profiles deliberately contain package names rather than arbitrary shell hooks. System changes that cannot be represented as packages belong in separately reviewed, idempotent configuration modules.

The builder checks the SHA-256 of Kubuntu 26.04.1 amd64, extracts the live SquashFS and provisions it in a chroot. It installs the union of all profile packages from Ubuntu, builds Micro-Manager, and caches the pinned Orthanc image for offline use. The build records installed amd64 and architecture-independent package versions with dpkg-query, repacks the filesystem and replays the upstream boot layout. The installer and KDE Plasma desktop come from Kubuntu. The base image is pinned, while Ubuntu package revisions can change between builds.

Future third-party applications must include a pinned upstream source, checksum/signature verification, license record, SBOM entry, sandbox decision, update owner, and documented removal path.

## Bundled pathology workflow

The ISO is the AllieOS shining path. It contains the local-first workflow under
`allieos.pathology` together with a digest-pinned Orthanc container with DICOMweb, GDCM and WSI. A desktop launcher starts the workflow service for the signed-in user;
Orthanc supplies the local image archive. The bundle provides the
patient-to-report domain model, immutable report history, tamper-evident audit
chain, metadata lookup, and DICOM WSI references needed for the pathology pilot.

Whole-slide pixels remain in the bundled Orthanc DICOMweb archive rather than
the workflow database. Both services are loopback-only by default. Institutions
must add identity, TLS, durable storage, and validation before remote or clinical
deployment. See [the pathology system design](PATHOLOGY_SYSTEM.md).
