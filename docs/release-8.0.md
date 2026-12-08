# OpenBSD 8.0 LoongArch64 development release

Rebuild status (2026-12-07): the compiler self-rebuild and qualification, full
base rebuild, native EFI loader, clean GENERIC.MP, RAMDISK and installer builds
have passed. Refreshed installer media passed EFI boot, download and disk setup;
the rebuilt GENERIC.MP passed EFI and virtual Ethernet/storage checks. Release
staging passed randomized relinking and the full file-manifest audit. Set
generation, archive inventories and verified export passed. Exact-artifact
fresh installation, upgrade, installed-system runtime, final virtual-device
and desktop/input checks passed. Audio/runtime, SMP, paging and debugger
acceptance remain pending. The release path and acceptance evidence below describe the earlier
checkpoint; they do not establish acceptance of the new rebuild. Follow
[the release plan](release-plan.md) for the ongoing work.

Available release status: 2026-12-05. The rebuilt and accepted local development release is
`build/release/8.0/loongarch64/`. The candidate passed final paging acceptance
and was promoted with all twelve checksums verified. The previous release is
preserved in `build/release-before-integrated/8.0/loongarch64/`.
This is an unsigned development port, not an upstream OpenBSD distribution
or a physical-hardware qualification.

## Artifacts and provenance

The release contains `bsd`, `bsd.rd`, `BOOTLOONGARCH64.EFI`,
`miniroot80.img`, `base80.tgz`, `comp80.tgz`, `game80.tgz`, `man80.tgz`,
`xbase80.tgz`, `xfont80.tgz`, `xserv80.tgz`, `xshare80.tgz` and `SHA256`.
The installer image is a raw disk image, not an ISO. All twelve candidate
artifacts were independently checked against its SHA256 manifest. The X sets
retain the previously audited Xenocara build; no Xenocara source changed.
`build/release-integrated-promotion.json` records this promotion and both
artifact manifests. `build/release-promotion.json` is historical.
There is no `SHA256.sig`; the automated installation explicitly accepts
unsigned development sets. Public signing, hosting and packages are deferred.

The upstream source archive signature and src/sys/xenocara archive checksums
were reverified using the OpenBSD 8.0 release key. Repeat this without downloading
or extracting with `python3 tools/fetch-source.py --component all --verify-only`.
Local evidence is
`build/release-source-reaudit.json`. The 63-file overlay baseline check passed on 2026-12-05.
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
| Native base and toolchain | `world-integrated`: clean build/install and native binary tools; `dns-integrated-verify`: corrected DNS configuration checks |
| Native release kernel and file inventory | `release-integrated-stage`: GENERIC.MP build, independent archive relink, strict set-file audit |
| Base sets | `release-integrated-sets`: archive inventories, checksums and verified export |
| Installer | `installer-integrated-native`: 61 utilities; `installer-integrated-native-assembly`: embedded root round trip; `installer-integrated-native-miniroot`: media creation/readback; `installer-integrated-native-efi-network`: EFI boot and download |
| Fresh installation | `release-integrated-fresh-install`: partitioning, filesystems, base/X extraction, GENERIC.MP relink |
| Installed system | `release-integrated-fresh-runtime`: EFI multiuser boot, native compilation, PF/CARP and filtered traffic, NFSv2/v3, kernel symbols, clean shutdown |
| Upgrade | `release-integrated-upgrade` and `release-integrated-upgraded-runtime`: same-version upgrade and repeated installed-system checks |
| Desktop | `release-integrated-xorg`: X11 readback and host scanout, software GLX pixels, keyboard and pointer events |
| Runtime and SMP | `release-integrated-runtime-audio`: TLS, C++ loading/exceptions, executable-cache synchronization; `release-integrated-smp-stress`: 20 four-CPU stress rounds |
| Audio | `release-integrated-runtime-audio-validation.log`: ten sndiod restart/playback cycles, each two seconds with matching frequency/stereo checks |
| Storage | `release-integrated-devices`: write/reboot/read for virtio block/SCSI, AHCI, NVMe and xHCI/EHCI/OHCI/UHCI storage |
| Ethernet | Same device suite: bidirectional IPv4/IPv6 payloads for virtio, e1000e and rtl8139 |
| Debugger | `release-integrated-efi-ddb`: exact installed symbols, boot configuration, traces, stepping, breakpoints, memory-fault recovery and three four-CPU resumes |
| Paging | `release-integrated-swap-pressure`: both data-verification passes, measured swap use, private swap removal and clean shutdown |

The device suite exited successfully using a debug-stripped copy of release
kernel SHA256
`928d219cf892829602fac9ca3f37383f8cec76a9e090814fc975d4c8afca008c`.
All loadable segment bytes and execution metadata were checked against the
released kernel (`build/release-integrated-device-kernel.json`). Device fixtures
use dedicated userland; installed userland is tested separately.
The QEMU audio capture had unset WAV length fields; the validator's existing
`--allow-unfinalized` mode checked complete PCM frames without modifying it.

## Limits and remaining qualification

The rebuilt candidate includes upstream machine-independent GENERIC facilities,
services, DDB and boot configuration. The clean world build, native kernel,
installer and release sets are complete, and the acceptance results above
apply to the regenerated and promoted release. Final paging acceptance
allocated 3,623,878,656 bytes against 3 GiB RAM and measured peak swap use of
1,341,587,456 bytes. Both verification passes, encrypted swap, cleanup and
synced shutdown passed; the host harness exited zero.

Additional integrated-kernel checks passed clone attachment, pair/VLAN/bridge
traffic, upstream WireGuard and software-RAID regressions, quota enforcement,
ext2 persistence and basic FUSE mounting (`integrated-services`). Earlier
paging acceptance passed two data-verification passes with measured swap use
(`integrated-swap-pressure`); the final upgraded-system rerun also passed.
These results do not establish exhaustive protocol or VM coverage, complete
debugger parity or physical router/desktop readiness.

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
- The promoted sets do not yet contain the subsequent kernel profiling and
  assembly/compiler return-check changes. Those changes are committed in the
  source repository. Separate cross-built profiling kernels passed four-CPU
  boot/debugger, collection/reset and matching-kernel gprof report tests. The
  native profiling kernel also passed those checks with matching symbols
  (`kernel-profile-native-report`). Userland profiling has a separate implementation.
- The updated compiler driver passed default-option selection, twelve C ABI
  cases, twelve C++ unwinding/thread-local cases and six mismatch cases in KVM.
  Assembly return-check primitives also passed separate runtime tests. Native
  compiler/runtime integration, clean self-rebuilding and the dependent base
  rebuild have since passed (`compiler-driver-self`, `world-driver-self`).
  The refreshed release artifacts still require final installed-set qualification. These results do not
  establish complete compiler or platform parity.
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
