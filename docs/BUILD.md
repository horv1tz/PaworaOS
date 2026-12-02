# Build the installer ISOs

[← PaworaOS](../README.md) · **English** · [Русский](BUILD.ru.md)

## GitHub Actions

The [ISO workflow](https://github.com/horv1tz/PaworaOS/actions/workflows/build-iso.yml) runs on manual dispatch or a `v*` tag. Ordinary pushes and pull requests run [profile checks](../.github/workflows/profiles.yml), not privileged ISO builds.

The `repository` job builds Calamares, `paru` and `yay` once and signs the packages and repository database with a temporary key. Both `iso` matrix jobs check the signer's fingerprint and use the same signed repository and Arch container digest. No project signing secret is required. This key is **not** a permanent release identity. ISO artifacts and checksums are retained for seven days; the workflow does not create a GitHub Release.

## Build locally

Use a disposable, trusted **Arch Linux x86_64 VM** with a native Linux filesystem, an HTTPS mirror in `/etc/pacman.d/mirrorlist` and space for two target roots, the live system, package caches and the ISO. On Windows, build inside the VM, not in Git Bash or on an NTFS share.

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

Each command builds one live edition. Each ISO in `out/` contains **both** `target-gnome.sfs` and `target-kde.sfs`. `prepare-profile.sh` alone only generates a profile. For less temporary disk use, prefix the build with `sudo env PAWORA_COMPACT_BUILD=1 bash scripts/build-iso.sh gnome` (or `kde`); this removes each staging root after compression. Keep unrelated files out of `build/`.

Mirrors serve rolling packages: two builds on different days need not be byte-identical. Next: [inspect the artifacts and boot them in a VM](TESTING.md).
