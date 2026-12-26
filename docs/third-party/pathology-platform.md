# Orthanc archive lifecycle

The pathology platform bundles the [Orthanc team's image](https://orthanc.uclouvain.be/book/users/docker-orthancteam.html) from `docker.io/orthancteam/orthanc`. The amd64 manifest digest in `allieos/release.py` is shared by the ISO builder, installer and both profile SBOMs. Core Orthanc uses GPL licensing and plugins may use AGPL. Review the exact libraries, source distribution obligations and notices before redistribution.

Skopeo copies the image to `/opt/allieos/orthanc-<digest>` during the build. On an existing Omarchy installation the profile downloads the same image once. The system service imports it into rootful Podman and starts it offline with DICOMweb, GDCM and WSI enabled. No host devices or host network namespace are required. The archive uses a named volume, `allie-orthanc`. The workflow stores its own database under `~/.local/share/allieos/`.

Only 127.0.0.1 ports 8042 (HTTP) and 4242 (DICOM) are published. Authentication is disabled for single-user evaluation. Local processes and containers with network access to the archive may reach it. Use synthetic data only. Validate access controls and isolation before any wider deployment.

AllieOS maintainers own vulnerability review, digest updates, plugin tests and rollback. Omarchy updates do not update the bundled container. Test a new digest in a fresh image with a copy of synthetic data and verify offline startup, DICOMweb queries and WSI viewing before release.

To retire the archive, run `sudo systemctl disable --now allie-orthanc.service`, remove its unit under `/etc/systemd/system` and run `sudo systemctl daemon-reload`. Remove the staged image directory and the matching Podman image after checking other uses. Preserve the archive volume and workflow database unless deletion is separately authorized.
