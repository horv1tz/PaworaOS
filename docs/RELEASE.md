# Testing and signing Pawora OS installation images

[← PaworaOS](../README.md) · **English** · [Русский](RELEASE.ru.md)

GitHub Actions builds are preview artifacts, not releases. Do not use the ephemeral CI key as the project's release identity. A signature authenticates the image; it does not demonstrate test results or Secure Boot support.

## Before publishing

1. Record the commit and build inputs. [Build the package repository and both ISOs](BUILD.md) in a trusted environment with the approved release key. Never copy the private key into an ISO, Git, or CI artifacts.
2. Test the exact images you intend to publish: run the [installation and first-boot matrix](TESTING.md), boot and install from USB on test PCs, update the installed system, and verify [file recovery](RECOVERY.md). List features such as same-disk Windows dual boot only after separate validation. Do not call a build stable if a required check is unfinished.
3. Update the [changelog](../CHANGELOG.md) with the commit, known limitations, and what was actually tested.

## Sign the images

On a trusted machine, run this as a regular user:

```bash
KEY='REPLACE_WITH_40_HEX_DIGIT_PRIMARY_FINGERPRINT'
bash scripts/sign-release.sh out build/release-signatures "$KEY"
```

The script compares each ISO to its `.sha256` file and signs a combined `SHA256SUMS` manifest. Publish both original ISOs, `SHA256SUMS`, `SHA256SUMS.asc`, the public key `paworaos-release.gpg`, and the changelog. Publish the full key fingerprint through a trusted channel independent of the download page. The script does not upload files or create a GitHub Release.

## Verify an ISO

Place the downloaded ISO, manifest, signature, and public key in one directory:

```bash
gpg --show-keys --with-fingerprint paworaos-release.gpg
```

Get the **full fingerprint from an independent, trusted channel**. Run the verifier with your actual paths and fingerprint:

```bash
bash scripts/verify-release.sh /path/to/image.iso /path/to/metadata "$TRUSTED_FINGERPRINT"
```

The verifier requires exactly one primary key in the supplied keyring and matches it against the trusted fingerprint. It then verifies the manifest signature and the checksum of the specific ISO you supplied. Proceed only if it prints `OK` for that image.

## Acceptance record

From a clean checkout of the exact build commit, use Python 3.11 or newer:

```bash
python3 scripts/release_checks.py init out ../acceptance.json
python3 scripts/release_checks.py check out ../acceptance.json
```

Initialize once, then fill in the record and run the second command. Keep the report outside the source tree. Record each of the eight offline and two online VM runs with a result and evidence link. Use the same ISO bytes for the [physical USB tests](TESTING.md) on dedicated blank disks. For each edition record the PC model, firmware (`bios` or `uefi`), tester alias, date (`YYYY-MM-DD`) and evidence. Omit serial numbers. Verify login after updating and rebooting, and compare the SHA-256 of a recovered test file. Mark only completed checks. Record unresolved failures in `open_blockers` and mark `blockers_reviewed` after triage.

The script checks report completeness and candidate hashes. The release manager still needs to verify build provenance, evidence and signatures. No release is published automatically.
