# OpenBSD 8.0 LoongArch64 development release

## Installable QEMU preview, 2026-12-17

The [public QEMU preview](https://github.com/basilisk-dev/openbsd-loongarch/releases/tag/v8.0-loongarch64-qemu.1) supersedes the local December 7
artifact snapshot for QEMU installation. It includes current native GENERIC.MP
and matching relink objects, the normal RAMDISK installer, a rebuilt EFI loader
that honors selected installer media, and all eight sets. Standard wscons raw
keyboard/VT options enable automatic Xorg configuration. Userland/compiler and
X sets retain qualified unchanged inputs.

Fresh offline and HTTP installs, same-version upgrade, installed EFI boot,
four-CPU stress/runtime checks, USB input, Xorg rendering/input, audio and normal
graphical user login passed under KVM. See the
[usage guide](qemu-release.md), [repeatable acceptance commands](qemu-validation.md)
and the release's provenance/log assets for exact scope. Physical USB remains
unresolved; the only successful physical boot report is the XB612B0_V1.2,
while the EA EXCELSIOR NL38-N11 and ASUS XC-LS3A6M showed black screens.

The promoted local tree remains `build/release/8.0/loongarch64/`.
`build/qemu-share-promotion.json` records the new hashes and preserves the
previous tree in `build/release-before-qemu1/8.0/loongarch64/`.
This preview is unsigned and does not include a public package repository.

## Historical qualification, 2026-12-07

The following record describes the earlier snapshot and tests, not a claim
that all of those device tests were repeated for the new preview.

Available release status: 2026-12-07. The compiler self-rebuild, full native
base rebuild, EFI loader, GENERIC.MP, RAMDISK, installer and release acceptance
have passed. The accepted local development release is
`build/release/8.0/loongarch64/`. Promotion verified all twelve checksums and
preserved the previous checkpoint in
`build/release-before-driver-self/8.0/loongarch64/`.
This is an unsigned development port, not an upstream OpenBSD distribution
or a physical-hardware qualification.

## Artifacts and provenance

The release contains `bsd`, `bsd.rd`, `BOOTLOONGARCH64.EFI`,
`miniroot80.img`, `base80.tgz`, `comp80.tgz`, `game80.tgz`, `man80.tgz`,
`xbase80.tgz`, `xfont80.tgz`, `xserv80.tgz`, `xshare80.tgz` and `SHA256`.
The installer image is a raw disk image, not an ISO. All twelve candidate
artifacts were independently checked against its SHA256 manifest. The X sets
retain the previously audited Xenocara build; no Xenocara source changed.
`build/release-driver-self-promotion.json` records this promotion and both
artifact manifests. `build/release-promotion.json` is historical.
There is no `SHA256.sig`; the automated installation explicitly accepts
unsigned development sets. Public signing, hosting and packages are deferred.

The upstream source archive signature and src/sys/xenocara archive checksums
were reverified using the OpenBSD 8.0 release key. Repeat this without downloading
or extracting with `python3 tools/fetch-source.py --component all --verify-only`.
Local evidence is
`build/release-source-reaudit.json`. The 64-file overlay baseline check passed on 2026-12-07.
Upstream source trees remain separate from tracked port adaptations.

## Acceptance evidence

The test names below identify local `build/` logs and result files. These
artifacts are deliberately excluded from git. Tests passed under KVM on the
LoongArch Linux host. Installed SMP acceptance uses QEMU `virt`, host CPU,
four CPUs, 8 GiB RAM and `kernel-irqchip=off`, with EDK2 EFI firmware.
The installer acceptance uses one CPU and 2 GiB RAM. These are tested profiles,
not a claim that arbitrary machine configurations work.

| Requirement | Evidence and scope |
| --- | --- |
| Native base and toolchain | `compiler-driver-self`: clean compiler self-build; `compiler-driver-self-check`: ABI qualification; `world-driver-self`: clean full base build and native binary tools |
| Native kernel and file inventory | `kernel-driver-self`: clean GENERIC.MP; `release-stage-driver-self`: randomized relink and strict set-file audit |
| Base sets | `release-sets-driver-self`: archive inventories, checksums and verified export |
| Installer | `efi-driver-self`, `ramdisk-driver-self`, `installer-driver-self` (61 utilities), `installer-assembly-driver-self`: native builds and embedded root round trip |
| Fresh installation | `release-driver-self-fresh`: partitioning, filesystems, base/X extraction, GENERIC.MP relink |
| Installed system | `release-driver-self-fresh-runtime`: EFI multiuser boot, native compilation, PF/CARP traffic, NFSv2/v3, kernel symbols, clean shutdown |
| Upgrade | `release-driver-self-upgrade` and `release-driver-self-upgraded-runtime`: same-version upgrade and repeated installed-system checks |
| Desktop | `release-driver-self-xorg`: X11 readback, host scanout, software GLX pixels, keyboard and pointer events |
| Runtime and SMP | `release-driver-self-runtime`: TLS, C++ loading/exceptions, executable-cache synchronization; `release-driver-self-smp`: 20 four-CPU stress rounds |
| Audio | `release-driver-self-audio-validation.log`: ten sndiod restart/playback cycles, each two seconds with frequency/stereo checks |
| Storage | `release-driver-self-devices`: write/reboot/read for virtio block/SCSI, AHCI, NVMe and xHCI/EHCI/OHCI/UHCI storage |
| Ethernet | Same device suite: bidirectional IPv4/IPv6 payloads for virtio, e1000e and rtl8139; 31 cases including storage and crypto |
| Platform devices | `release-driver-self-balloon`, `release-driver-self-rtc`, `release-driver-self-rng-default-interval`: balloon return, RTC read/write, repeated entropy completion at the unchanged GENERIC interval |
| Debugger | `release-driver-self-efi-ddb`: exact installed symbols, boot configuration, traces, stepping, breakpoints, memory-fault recovery and three four-CPU resumes |
| Paging | `release-driver-self-swap`: both data-verification passes, encrypted swap use, private swap removal and clean shutdown |

The aggregate local evidence is `build/release-driver-self-acceptance-review.json`;
individual audit files record log hashes and bounded assertions.

The device suite exited successfully using a debug-stripped copy of release
kernel SHA256
`ba87f855c0c8ca03280c5eb12cdf7e37d855e3c7f7958049b19af820b5116665`.
All loadable segment bytes and execution metadata were checked against the
released kernel (`build/release-driver-self-device-kernel.json`). Device fixtures
use dedicated userland; installed userland is tested separately.
The QEMU audio capture had unset WAV length fields; the validator's existing
`--allow-unfinalized` mode checked complete PCM frames without modifying it.

## Limits and remaining qualification

The rebuilt candidate includes upstream machine-independent GENERIC facilities,
services, DDB and boot configuration. The clean world build, native kernel,
installer and release sets are complete, and the acceptance results above
apply to the regenerated and promoted release. Final paging acceptance
allocated 3,623,878,656 bytes against 3 GiB RAM and measured peak swap use of
1,341,714,432 bytes. Both verification passes, encrypted swap, cleanup and
synced shutdown passed; the host harness exited zero.

Additional integrated-kernel checks passed clone attachment, pair/VLAN/bridge
traffic, upstream WireGuard and software-RAID regressions, quota enforcement,
ext2 persistence and basic FUSE mounting (`integrated-services`). Earlier
paging acceptance passed two data-verification passes with measured swap use
(`integrated-swap-pressure`); the final upgraded-system rerun also passed.
These results do not establish exhaustive protocol or VM coverage, complete
debugger parity or physical router/desktop readiness.

- The promoted release above predates the physical-platform ACPI work. Its USB
  boot failed on the development host and an EA Excelsior laptop. The current
  source adds firmware-driven ACPI discovery, GOP/SPCR consoles, PCI and
  interrupt routing, and retains loader errors visibly. The rebuilt native EFI
  loader and reviewed RAMDISK installer have passed KVM ACPI boot, USB keyboard
  and disk-preparation checks. The corrected installer also completed offline
  USB installation of all eight previous release sets with kernel relinking.
  The final all-sets ACPI USB subsequently passed installation of matching
  regenerated sets and installed four-CPU runtime checks, including native
  compilation, symbols, USB input and 20 SMP workload rounds. This candidate
  is ready for physical testing; physical boot remains unvalidated. See
  [the hardware-test guide](physical-acpi-test.md) for the separate candidate
  paths, checksum and documented platform limits.
- Physical NICs, Wi-Fi, USB controllers and GPUs have no hardware validation.
  Expanded driver compilation is recorded separately in `driver-coverage.csv`;
  network auditing reports 134 configured attachments and 55 reviewed exclusions.
  Intel graphics and `ste`, `wb`, `tl`, `nge`, `lge` are excluded by user request.
- Graphics acceptance covers QEMU framebuffer and llvmpipe software rendering,
  not accelerated physical AMD graphics. Firmware-dependent devices need
  appropriate firmware and hardware testing.
- DMA tags currently require coherent DMA. `bus_dma.c` explicitly rejects
  non-coherent tags. PCI interrupt mapping requires the supported PCH controller
  binding; other platform interrupt topologies are not established by these tests.
- The promoted sets now include the compiler and assembly return-check changes
  and rebuilt kernel profiling support. The compiler passed twelve C ABI cases,
  twelve C++ unwinding/thread-local cases and six mismatch cases, followed by
  clean self-build, base rebuild and installed runtime qualification. Separate
  profiling kernels passed collection/reset and matching-kernel gprof checks
  (`kernel-profile-native-report`); those earlier tests are not a rerun on the
  final release kernel. These results do not establish exhaustive compiler,
  profiling or platform parity.
- External Linux-style initrd handoff is rejected by `memory.c`. The supported
  installer embeds its ramdisk in `bsd.rd` and does not use that path.
- Preservation of the previous boot's message buffer is not implemented.
- Installer `MDKERNEL=GENERIC.MP` matches the shipped kernel. A custom UP release
  would need corresponding installer metadata; it is not this release profile.
- Upgrade validation is same-version only. OpenBSD 8.1 migration, future source
  compatibility and version-to-version upgrades remain future work.

## Maintenance

Keep downloaded upstream sources pristine and commit adaptations on `master`.
Do not commit `build/`, `downloads/` or `upstream/`. Before a source refresh,
verify the new official signing key/archive signatures, run the upstream baseline
check, and review changed overlays rather than silently accepting drift.
Repeat clean native world, kernel, set inventory, installer, installation/upgrade
and device/runtime acceptance for the refreshed release. A baseline match or
successful compilation alone cannot qualify a future release.

See [the release plan](release-plan.md) for build-stage recovery details and
[driver coverage](driver-coverage.md) for exclusions and historical evidence.
