# Publishing source and build artifacts

## Source repository

The public source repository is
[basilisk-dev/openbsd-loongarch](https://github.com/basilisk-dev/openbsd-loongarch).
The source branch is `master`; preserve its existing history. The maintainer's
checkout uses `https://github.com/basilisk-dev/openbsd-loongarch.git` as `origin`.
After committing and validating a change:

```sh
git remote -v
git push origin master
```

Check that `origin` points to the intended repository before pushing. Do not
force-push over independent remote history. A normal push includes tracked
source history; ignored build/download/upstream directories stay local.

The repository includes contribution guidelines, a small source-only check
target, and optional GitHub issue/PR templates and CI. On another host, run
`make check-contributor` in its CI using a 64-bit Linux worker with Python and a
C compiler. That check is not a kernel build or QEMU qualification.

### Preparation validation, 2026-12-17

The contributor instructions were exercised in a clean source snapshot with no
existing build outputs. Only the cached official source archives and signed
manifest were supplied; `make source` authenticated and extracted them again.
The source-only and upstream-dependent checks passed, including all 68 pristine
overlay hashes. Four previously omitted ACPI/I2C/USB overlay baselines were
recorded after reviewing their differences against the authenticated originals.

`make check-host` and `JOBS=8 make kernel` passed, producing a linked 391-object
BRINGUP kernel. Its KVM entry test passed all five RAM/CPU topology profiles
through root selection. This is validation of the documented first-build path,
not a new full release build. Logs are local `build/contributor-*.log` files.
After publication, [GitHub Actions run 50114172492](https://github.com/basilisk-dev/openbsd-loongarch/actions/runs/50114172492)
passed the source-only checks at commit `95e4a58` on its Ubuntu worker.

The tracked history was inspected for generated artifacts: no build/download/
upstream paths or disk-image archives were found, and no individual blob exceeds
5 MiB. The imported LLVM-family license texts match the authenticated source
archives. No existing release or hardware-test image was added to Git.

## Installable QEMU preview

[v8.0-loongarch64-qemu.1](https://github.com/basilisk-dev/openbsd-loongarch/releases/tag/v8.0-loongarch64-qemu.1) is the installable preview published
on 2026-12-17. Its `install80-loongarch64-qemu.img.gz` contains the normal
installer and all eight sets. `openbsd80-loongarch64-release-tree.tar.gz` preserves
`8.0/loongarch64/` for a download server. The release also contains compressed
and expanded-image checksums, the set manifest, `QEMU.md`, `provenance.json`
and `validation-logs.tar.gz`.

Source changes are committed on `master`; binaries are release assets, not
Git blobs. Provenance records the source commit, native kernel/EFI refresh,
retained userland and X inputs, actual QEMU commands, firmware hashes and
validation logs. The same media passed fresh offline and HTTP installation,
upgrade and installed runtime checks. Normal graphical login and automatic
Xorg input were also tested. See [QEMU acceptance](qemu-validation.md).

Physical reports are explicit in the release notes: only the Loongson
XB612B0_V1.2 (12-core 3B6000) has reached userspace, with broken USB input.
EA EXCELSIOR NL38-N11 and ASUS XC-LS3A6M showed black screens. This new image
has QEMU qualification, not new physical validation. Signing, package hosting
and a fully reproducible clean release pipeline remain unfinished.

## Latest physical test build

Published as [v8.0-loongarch64-pic32-test.1](https://github.com/basilisk-dev/openbsd-loongarch/releases/tag/v8.0-loongarch64-pic32-test.1)
on 2026-12-17. The five release assets are the gzip-compressed image, its checksum,
the expanded image's checksum, `provenance.json` and `bundled-sets-SHA256`.
The compressed image is 614,222,158 bytes (586 MiB); SHA256 is
`a0a67ef180b8e12b4a1a70184ecdf6a1229950fcbce450cc06d6e40197404e4a`.
Its decompressed bytes match the verified raw image below. The release is marked
as a prerelease, with the tag pointing to the actual boot-kernel source commit.

Do not commit the 2 GiB raw image to Git or Git LFS. Publish it as an explicitly
experimental release asset, or on a separate download server, with its checksum:

- Source commit: `1b98f72` (paired 32-bit bridge register accesses).
- Image: `build/install80-loongarch64-pic32-test.img`.
- Checksum file: `build/install80-loongarch64-pic32-test.img.sha256`.
- SHA256: `7ca2064a140e19e1fa50c85b3a4f44bc33b8e1351f03f05a702f88cc8a05251c`.
- Scope: boot-only physical test, installation disabled. KVM EHCI storage and
  interrupt checks and xHCI/OHCI keyboard checks passed. Physical USB success
  remains unconfirmed. Bundled sets predate the latest kernel adaptations.

Use the [physical test guide](physical-acpi-test.md) for instructions and
limitations. Do not advertise this candidate as a complete, matching release.
The image also depends on the local diagnostic filesystem and older bundled
sets; its source commit alone is not a claim of byte-for-byte reproducibility.
Record those inputs if distributing it.

Before uploading any image, verify its checksum from `build/`:

```sh
sha256sum -c install80-loongarch64-pic32-test.img.sha256
```

For a release page, include the source commit/tag, upstream version, artifact
checksums, exact tested hardware/VM profiles, known failures and whether
installation is enabled. Keep raw disks, compressed disks and checksums clearly
named; a raw `.img` is not an ISO. If an image is compressed, publish a checksum
for the compressed download as well. A checksum is not a release signature.

## Future complete releases

Keep the upstream-style directory convention, for example
`8.0/loongarch64/{bsd,bsd.rd,BOOTLOONGARCH64.EFI,miniroot80.img,*80.tgz,SHA256}`.
Only publish a complete release after its sets, installer and installed kernels
agree on their source version and pass the release acceptance tests. Preserve
the corresponding provenance and license notices. Public signing, hosting and
packages remain separate unfinished work; do not imply upstream endorsement.
