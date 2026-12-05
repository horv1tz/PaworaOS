# Verify PaworaOS from Windows/WSL

Run the commands below **inside a WSL 2 Linux shell**, from the repository root. This is for testing an existing ISO, not for building one. No administrator access, network in the guest, host mounts in the guest, or physical disks are required. The checkout and ISO can be under `/mnt/c`; keep temporary VM files on the native Linux filesystem (`TMPDIR=/tmp`).

## Check the test host without an ISO

With Linux QEMU (`qemu-system-x86_64` and `qemu-img`), Ubuntu-style 4 MiB OVMF files in `/usr/share/OVMF`, Tesseract English/Russian data, and Python 3.11+ with Pillow already available:

```bash
TMPDIR=/tmp PAWORA_VM_INTEGRATION=1 python3 -B tests/test_vm_install.py -v
```

This exercises QMP screenshots and media attachment under software emulation: BIOS CD is read-only, UEFI USB uses a disposable overlay, and the next UEFI launch has only the virtual target disk and firmware. The synthetic media is **not bootable**. A pass verifies the harness, not a PaworaOS image.

## Install an existing preview in a disposable VM

Extract a trusted workflow artifact with its companion checksum. Use the actual image path in the commands below:

```bash
image=/path/to/paworaos-gnome-BUILD-x86_64.iso
(cd "$(dirname -- "$image")" && sha256sum --strict -c -- "$(basename -- "$image").sha256")
TMPDIR=/tmp python3 tests/vm-install.py gnome "$image" evidence/gnome-uefi-to-kde \
    --firmware uefi --target kde --accel tcg
```

Omit `--accel tcg` only when `/dev/kvm` is usable by your current Linux user. TCG uses software emulation and is slower; a timeout there does not by itself prove a boot or installer regression. Retain the screenshots and report the accelerator alongside the firmware, edition and target desktop. A matching checksum is not a release signature, and testing an older artifact does not verify changes in your checkout.

The full artifact inspection in [TESTING.md](TESTING.md) also needs Arch's `lsinitcpio`. A new ISO still requires the privileged Arch builder and signed installer repository described in [BUILD.md](BUILD.md); the WSL VM test does not provide either.
