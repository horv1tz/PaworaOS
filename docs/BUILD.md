# Build the installer ISOs

Both editions use the UTC timestamp of the shared package repository, falling back to the database modification time for older repositories. If a filename already exists, the build keeps the new files in `out/.publish.*` and fails. Archive the existing ISO and checksum together before rebuilding.

[← PaworaOS](../README.md) · **English** · [Русский](BUILD.ru.md)

## GitHub Actions

The [ISO workflow](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) runs on manual dispatch or a `v*` tag. Ordinary pushes and pull requests run [profile checks](../.github/workflows/profiles.yml), not privileged ISO builds.

The `repository` job builds Calamares, `paru`, `yay`, and the PaworaOS packages once and signs the packages and repository database with a temporary key. The [Calamares patch](../scripts/patches/calamares-partition-plan.patch) exposes the partitioning target for preflight checks. Rebuild any older local installer repository that does not contain this patch. Both `iso` matrix jobs check the signer's fingerprint and use the same signed repository and Arch container digest. No project signing secret is required. This key is **not** a permanent release identity. ISO artifacts and checksums are retained for seven days; the workflow does not create a GitHub Release.

## Build locally in WSL 2

Start Docker Desktop in **Linux containers** mode with the WSL 2 backend, and enable your distribution under **Settings → Resources → WSL Integration**. A local Linux Docker Engine accessible from WSL also works. If the Docker Desktop context in WSL reports a local `npipe` endpoint, the script reaches it through `docker.exe`. To check the engine from WSL, run `docker info`, or `docker.exe info` for `npipe`. Use x86_64 Windows, an internet connection, and enough free space on the Docker disk (budget at least 50 GB), plus room for the exported ISOs.

From the repository root in a WSL terminal (not PowerShell or Git Bash):

```bash
bash scripts/build-wsl.sh gnome       # GNOME only
bash scripts/build-wsl.sh kde         # KDE only
bash scripts/build-wsl.sh all         # both editions, one package repository
# Optional: choose a different parent directory for the output
bash scripts/build-wsl.sh all '/mnt/c/Users/USERNAME/Downloads/PaworaOS'
```

The script stages the current sources, including local edits, in temporary Linux Docker volumes, so the checkout can be under `/mnt/c`. It builds Calamares, the helpers, and PaworaOS packages with a disposable signing key. It checks loop devices and mounts before building, and verifies each ISO's contents and SHA-256 before exporting. Finished files appear in a new directory under `out/wsl/` or the output parent you pass as the second argument. These are preview images, not signed releases.

The `mkarchiso` stage uses `docker run --privileged`: run it only with trusted PaworaOS sources on your own machine. If the loop-device check fails or your Docker policy blocks privileged containers, use an Arch VM instead.

## Build manually in Arch Linux

Use a disposable, trusted **Arch Linux x86_64 VM** with a native Linux filesystem, an HTTPS mirror in `/etc/pacman.d/mirrorlist` and space for two target roots, the live system, package caches and the ISO.

### 1. Prepare the builder

```bash
sudo pacman -Syu --needed archiso arch-install-scripts base-devel git gnupg \
  squashfs-tools libisoburn python python-pillow python-yaml python-jsonschema polkit-qt6 rust go
git clone https://github.com/horv1tz/PaworaOS.git
cd PaworaOS
bash tests/check-profiles.sh
python tests/test_installer.py
```

### 2. Sign the local repository once for both editions

Review the pinned AUR recipes in [build-installer-repo.sh](../scripts/build-installer-repo.sh). Use a signing-capable **test key** belonging to your build user (`gpg --full-generate-key` if needed). Look up its full primary fingerprint with `gpg --list-secret-keys --with-fingerprint`. Never commit the private key or copy it to the ISO.

```bash
# Run as the normal build user. makepkg may request sudo for dependencies.
KEY='REPLACE_WITH_40_HEX_DIGIT_PRIMARY_FINGERPRINT'
bash scripts/build-installer-repo.sh build/installer-repo "$KEY"
gpg --show-keys --with-fingerprint build/installer-repo/paworaos.gpg
```

The output directory must be new. Compare the displayed fingerprint with your own **before** trusting the public key in the disposable builder:

```bash
sudo pacman-key --add build/installer-repo/paworaos.gpg
sudo pacman-key --lsign-key "$KEY"
```

### 3. Build and verify

```bash
sudo bash scripts/build-iso.sh gnome
sudo bash scripts/build-iso.sh kde
(cd out && sha256sum -c ./*.iso.sha256)
```

Each command builds one live edition. Each ISO in `out/` contains **both** `target-gnome.sfs` and `target-kde.sfs`. Each target image installs signed `pawora-release`, `pawora-branding`, and its matching settings package (`pawora-settings-gnome` or `pawora-settings-kde`). Rebuild any local installer repository created before these packages were added. The build-only repository URL is not stored in the installed system. `prepare-profile.sh` alone only generates a profile. For less temporary disk use, prefix the build with `sudo env PAWORA_COMPACT_BUILD=1 bash scripts/build-iso.sh gnome` (or `kde`); this removes each staging root after compression. Keep unrelated files out of `build/`.

Mirrors serve rolling packages: two builds on different days need not be byte-identical. Next: [inspect the artifacts and boot them in a VM](TESTING.md). For publication, follow the separate [release procedure](RELEASE.md) instead of using a test key.

## Where to find the sources

| Path | Contents |
| --- | --- |
| [`profiles/`](../profiles/) | Package lists for the live environment and installed systems |
| [`packages/`](../packages/) | Build recipe for the PaworaOS identity, branding, and desktop settings packages |
| [`overlay/`](../overlay/) and [`live-files/`](../live-files/) | Shared live files and edition-specific settings |
| [`overlay/etc/calamares/`](../overlay/etc/calamares/) and [`overlay/usr/lib/calamares/modules/pawora/`](../overlay/usr/lib/calamares/modules/pawora/) | Installer configuration, UI, and the PaworaOS Calamares module |
| [`boot-artwork/`](../boot-artwork/) | GRUB and Plymouth boot artwork |
| [`scripts/`](../scripts/) and [`tests/`](../tests/) | Build scripts, profile and ISO checks, and installer tests |
