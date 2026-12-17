# OpenBSD / LoongArch64

An independent, experimental port of OpenBSD 8.0 to LoongArch64. This repository
contains the architecture implementation, adaptations to upstream code, build
tools, and regression tests. It is not an official OpenBSD port or distribution.

The project aims to support QEMU and ACPI-based LoongArch machines, keep changes
maintainable across OpenBSD releases, and eventually provide the familiar
`8.0/loongarch64/` release layout. Contributions and hardware reports are welcome.

## Current status

Status reviewed 2026-12-17; the latest hardware-test source is commit `1b98f72`.

| Area | Evidence and limitations |
| --- | --- |
| Base system and compiler | Native compiler self-build, base build and installed runtime passed on QEMU/KVM. |
| Installer and release sets | Local installation and upgrade tests passed under KVM. There is no public signed release or package repository. |
| Xenocara | X sets and software-rendered desktop tests passed in virtual environments. This does not establish physical GPU acceleration. |
| Virtual devices | Storage, network and input tests passed for selected QEMU devices; see the coverage records below. |
| Physical desktop | Only the Loongson XB612B0_V1.2 board with a 12-core 3B6000 has successfully booted to userspace. USB input does not work on this board; chipset interrupt delivery is the active blocker. |
| Latest hardware candidate | Changes chipset accesses to paired 32-bit operations. KVM tests passed; physical results are pending. Installation is disabled, and its bundled sets predate these kernel fixes. |
| Other hardware | The EA EXCELSIOR NL38-N11 and ASUS XC-LS3A6M did not boot successfully; both showed a black screen. Compiled drivers must not be treated as physically validated. |

The [release record](docs/release-8.0.md), [driver coverage](docs/driver-coverage.md),
[physical test guide](docs/physical-acpi-test.md), and
[Linux interrupt comparison](docs/linux-interrupt-comparison.md) give the evidence
and its limits. Paths under `build/` in those records are local artifacts, not
downloads included in this repository.

## Test image download

The [experimental PIC32 boot-test prerelease](https://github.com/basilisk-dev/openbsd-loongarch/releases/tag/v8.0-loongarch64-pic32-test.1)
contains a compressed disk image, checksums and provenance. Installation is
disabled, and physical USB input remains unverified. Read the release notes
before using it; GitHub's source archives do not contain the disk image.

## Start here

With Python 3.11+, GNU make, a host C compiler and standard Linux command-line
tools:

```sh
git clone https://github.com/basilisk-dev/openbsd-loongarch.git
cd openbsd-loongarch
make check-contributor
```

This runs source-only regressions without downloading OpenBSD, starting QEMU,
or requiring LoongArch hardware. It does not build or qualify the OS.

Follow [getting started](docs/getting-started.md) to authenticate the pinned
sources and build a kernel from a fresh checkout. Read
[CONTRIBUTING.md](CONTRIBUTING.md) before submitting a change. The most useful
next tasks are listed in the [roadmap](docs/roadmap.md).

## Repository map

| Path | Purpose |
| --- | --- |
| `port/` | New architecture files and replacements for selected upstream files. |
| `tools/` | Source fetching, overlays, host tools, builds, validation and release staging. |
| `bootstrap/` | Early kernel/userland fixtures and native build/test scripts. |
| `docs/` | Status, driver evidence, hardware investigation and maintenance records. |
| `licenses/` | License texts accompanying adapted LLVM-family sources. |
| `upstream/`, `downloads/`, `build/` | Locally generated or fetched content, excluded from Git. |

Upstream sources stay pristine. The [overlay baseline](docs/upstream-baseline.json)
records the originals replaced by this port so changes in a later OpenBSD
release cannot silently disappear under an overlay. The long development
narrative is preserved in [development history](docs/development-history.md).

## Source and binary distribution

Commit source, scripts and documentation to Git. Publish disk images and sets
as separate release assets, with a source commit, checksums and validation scope;
see [publishing](docs/publishing.md). A clone does not contain the maintainer's
VM images, release sets, logs or downloaded upstream trees.

Original project files use the [ISC license](LICENSE). Adapted upstream files
retain their own notices and terms; see [third-party sources](THIRD_PARTY.md).
