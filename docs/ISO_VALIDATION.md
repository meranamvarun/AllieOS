# ISO validation

After building the release image, use xorriso and 3cpio to validate the ISO9660
contents, embedded MD5 manifest, Plymouth splash, volume ID and BIOS/UEFI boot records.
GRUB loads `/casper/initrd` directly, so changes inside the live filesystem alone
cannot update this splash. Boot the rebuilt image with graphics enabled and check
for AllieOS between GRUB and the desktop. Repeat after offline installation.

```bash
bash scripts/verify-iso.sh build/live/allieos-rainbow-dress-0.1.0-amd64.iso
```

To build one of the smaller editions, set `ALLIEOS_EDITION` to `core`,
`laboratory` or `research`; the default is `complete`. For example:

```bash
sudo env ALLIEOS_EDITION=core bash scripts/build-image.sh
bash scripts/verify-iso.sh build/live/allieos-rainbow-dress-0.1.0-amd64-core.iso
```

For a serial boot smoke check on Linux, install `qemu-system-x86` and run:

```bash
bash scripts/smoke-iso-qemu.sh build/live/allieos-rainbow-dress-0.1.0-amd64.iso
```

The check disables networking, uses software emulation and 4 GiB RAM, then waits
90 seconds before stopping QEMU. It passes only when QEMU runs through the
timeout and its serial output contains the `ALLIEOS_GRUB_READY` marker. A timeout
without that marker fails. This verifies that firmware reached the branded GRUB
configuration; it does not verify that the live desktop or installer completed
startup. Set `QEMU_SMOKE_SECONDS` to change the window. For an additional UEFI
run, set `OVMF_CODE` to a readable OVMF firmware image, for example:

```bash
OVMF_CODE=/usr/share/OVMF/OVMF_CODE_4M.fd bash scripts/smoke-iso-qemu.sh IMAGE.iso
```

## Offline Linux VM acceptance

Use a Linux host and keep the guest disconnected from the network during
acceptance:

1. Run `scripts/verify-iso.sh` against the final ISO and confirm that its
   embedded checksums, volume ID and BIOS/UEFI entries pass.
2. Run `scripts/smoke-iso-qemu.sh`. Confirm the BIOS marker check passes. If
   OVMF is installed, repeat with `OVMF_CODE` set to its firmware file.
3. For an interactive desktop check, start QEMU with a graphical display and
   no NIC, for example `qemu-system-x86_64 -m 4096 -nic none -cdrom IMAGE.iso
   -boot order=d`. Choose the live session in GRUB and confirm the desktop
   reaches a usable state.
4. Open the Control Center. On Complete and Laboratory, also open the
   pathology workflow and Micro-Manager and verify the archive service. Stop here if any step requires network access or
   fails; record the ISO edition, firmware mode and failure point with the
   result.

5. Attach a fresh disposable virtual disk. Boot the installer offline, install
   to that blank disk only, eject the ISO and reboot without networking.
   Verify the installed edition in /etc/allieos-edition, run `alliectl list`,
   and repeat the desktop checks. Record the ISO digest and results.

The scripts do not build or modify the ISO. Release SHA-256 files should still
be checked after copying an artifact to its destination.
