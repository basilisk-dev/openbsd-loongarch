# Getting started

These instructions start from a source checkout, without the maintainer's
`build/` directory. Run commands from the repository root. Full release
assembly is a separate workflow from the initial kernel build below.

## Source-only checks

Requirements: Linux, Python 3.11 or newer, GNU make, a C compiler available as
`cc` (or set `CC` to a compiler executable), and standard POSIX shell utilities.
The C regression models assume a 64-bit host. No Python packages are required
for this step.

```sh
make check-contributor
```

This parses project Python tools and runs the existing interrupt-delivery,
interrupt-probe, EHCI firmware-handoff and kernel-config timestamp regressions.
The C models compile selected real implementation functions with mocked I/O.
They exercise behavior but do not establish physical device support.

## Fetch the pinned sources

Install Python's `cryptography` package using your distribution's package
manager, or an activated virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install cryptography
make source
```

`tools/fetch-source.py` verifies the signed checksum manifest against its pinned
OpenBSD 8.0 key, verifies `src.tar.gz` and `sys.tar.gz`, then extracts them under
`upstream/openbsd-8.0/`. Downloads are cached in `downloads/`. Stop and investigate
signature or checksum failures. Do not edit the extracted sources.

```sh
make check-upstream-baseline
make check-contributor-upstream
```

The second target adds the ACPI/PCI and USB BAR regressions, which need upstream
headers. To fetch Xenocara for later desktop work:

```sh
python3 tools/fetch-source.py --component xenocara
```

## Build the first kernel

Additional host tools:

- Clang with the LoongArch backend, LLD and LLVM utilities (`llvm-nm`,
  `llvm-readelf` and `llvm-objdump`) available on `PATH`.
- A host C compiler, Bison, Flex and the libbsd development headers/library.
- GNU make and tar.

The development host has Clang/LLVM 22.1.8, Python 3.14.10 and QEMU 11.0.1.
Other versions need their own validation. Some scripts invoke `clang` and
`ld.lld` directly; put the intended versions on `PATH` rather than assuming
every script honors the top-level Makefile variables.

```sh
make check-host
JOBS=8 make kernel
```

The output is `build/kernel/BRINGUP/bsd`, a linked LoongArch ELF kernel. `JOBS`
controls the object-build concurrency. `make kernel-objects` alone only makes a
relocatable object bundle; it is not a bootable image.

This BRINGUP kernel is a developer fixture. It is neither an installer nor the
GENERIC.MP release kernel, and no root filesystem is included. The source
archives total roughly 273 MiB; allow several GiB for extraction and this build.
Native compiler/world work uses much larger guest disks (historically 16–64 GiB
each) and can accumulate hundreds of GiB across checkpoints.

## Optional KVM entry test

On a LoongArch Linux host with QEMU and working `/dev/kvm` access:

```sh
python3 tools/check-kernel-entry.py qemu-system-loongarch64
```

If access is provided through the `kvm` group and the current session has not
picked it up, run the command through `sg kvm -c '…'` or start a new login.
The test explicitly uses KVM and the host CPU. It runs five RAM/CPU topology
profiles, checks entry through the root-device prompt, then terminates each VM.
It does not test root mounting or userland, and must not be confused with an
installation test. Logs are `build/kernel-entry-*.log`.

QEMU is not required for the source checks or cross compilation. Do not claim
those checks prove a boot on another host architecture.

## Continue toward a system build

The Makefile has individual userland, toolchain, native-build, installer and
device targets. Many later steps consume images produced by earlier steps.
The [release record](release-8.0.md) describes the accepted local build and
validation scopes; the [release plan](release-plan.md) and
[development history](development-history.md) retain detailed command sequences.
Historical image filenames are not files supplied by a fresh clone.

A consolidated, independently reproduced full release recipe is still needed;
do not present the historical checkpoint chain as a one-command release build.
See the [roadmap](roadmap.md) for this and other contribution opportunities.
