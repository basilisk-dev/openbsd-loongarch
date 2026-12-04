# OpenBSD 8.0 LoongArch64 development release

Status: 2026-12-04. The local consolidated release is
`build/release/8.0/loongarch64/`. It is an unsigned development port, not an
upstream OpenBSD distribution or a physical-hardware qualification.

## Artifacts and provenance

The directory contains `bsd`, `bsd.rd`, `BOOTLOONGARCH64.EFI`,
`miniroot80.img`, `base80.tgz`, `comp80.tgz`, `game80.tgz`, `man80.tgz`,
`xbase80.tgz`, `xfont80.tgz`, `xserv80.tgz`, `xshare80.tgz` and `SHA256`.
The installer image is a raw disk image, not an ISO. All twelve artifacts were
hash-checked against the integrated candidate during canonical promotion.
`build/release-promotion.json` records hashes and source/destination paths.
There is no `SHA256.sig`; the automated installation explicitly accepts
unsigned development sets. Public signing, hosting and packages are deferred.

The upstream source archive signature and src/sys/xenocara archive checksums
were reverified using the OpenBSD 8.0 release key. Repeat this without downloading
or extracting with `python3 tools/fetch-source.py --component all --verify-only`.
Local evidence is
`build/release-source-reaudit.json`. The 56-file overlay baseline check passed.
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
| Native base and toolchain | `world-expanded-idle-native`: clean build/install, native ELF binary tools, clean shutdown |
| Native release kernel and file inventory | `release-expanded-manifest-stage`: GENERIC.MP build, independent archive relink, strict set-file audit |
| Base sets | `release-expanded-native-sets`: archive inventories and checksums; native export verified |
| Installer | `installer-expanded-native`: 61 utilities and multicall link; `installer-expanded-mp-assembly`: root filesystem round trip; `installer-expanded-mp-media`: GPT/FAT/FFS checks |
| Fresh installation | `installed-expanded-mp-release`: partitioning, filesystem creation, base/X extraction, successful GENERIC.MP relink |
| Installed system | `installed-expanded-mp-boot`: EFI multiuser boot, native compilation, PF/CARP and filtered traffic, NFSv2/v3, kernel symbols, clean shutdown |
| Upgrade | `upgraded-expanded-mp-release` and `upgraded-expanded-mp-boot`: same-version upgrade and repeated installed-system checks |
| Desktop | `expanded-release-xorg`: X11 readback matches host scanout, software GLX pixels, keyboard and pointer events |
| Runtime and SMP | `expanded-release-runtime`: TLS, C++ loading/exceptions, executable-cache synchronization, 20 four-CPU/eight-worker stress rounds |
| Audio | Same runtime run, plus `expanded-release-audio-validation.log`: ten sndiod restart/playback cycles, each two seconds with matching frequency/stereo checks |
| Storage | `expanded-release-device-matrix.json`: write/reboot/read for virtio block/SCSI, AHCI, NVMe and xHCI/EHCI/OHCI/UHCI storage |
| Ethernet | Same matrix: bidirectional 256 KiB payloads over IPv4 and IPv6 for virtio, e1000e and rtl8139 |

All 22 device-matrix runs exited successfully using the exact released kernel
SHA256 `582ad5c05751bf715c6d9dc0fef6f68cb3b1cff61a1c22bd8a47ab5775384ca1`.
Device fixtures use dedicated userland; installed userland is tested separately.
The QEMU audio capture had unset WAV length fields; the validator's existing
`--allow-unfinalized` mode checked complete PCM frames without modifying it.

## Limits and remaining qualification

**Release-image gap:** the currently published local development artifacts
still lack the newer standard machine-independent facilities. Current source
GENERIC includes upstream sys/conf/GENERIC, including services and DDB/boot
configuration. SERVICES and DEBUGGER now remain as compatibility configuration
names; the earlier candidate artifacts retain their original configurations.

Candidate runtime checks passed clone attachment, pair/VLAN/bridge traffic,
upstream WireGuard and software-RAID regressions, quota enforcement, ext2
persistence and basic FUSE mounting. The SERVICES native build passed. DDB
passed EFI symbol loading, readable traces, breakpoints, stepping, repeated
four-CPU resumes and native work after resume. Integrated GENERIC.MP passed its
cross-build and direct-boot debugger/boot-configuration checks. The native
DEBUGGER build and export completed; its runtime log records boot configuration,
three four-CPU debugger resumes, native compilation and synced powerdown.
The normal native GENERIC.MP build also passed and exported its matching 1,671
relink objects. That exact native kernel passed direct-boot configuration,
debugger stepping/breakpoints, three four-CPU resumes, native compilation and
clean shutdown (`integrated-native-kernel-acceptance`). The clean world rebuild
remains running. `integrated-native-kernel-efi` also passed installed EFI
multiuser boot, native compilation, filtered traffic, NFSv2/UDP and NFSv3/UDP/TCP,
kernel-symbol access, background relinking and clean shutdown.
`integrated-native-kernel-efi-ddb` passed symbolic debugger and boot-configuration
checks with the native EFI loader and exact installed native kernel, including
three four-CPU resumes, native compilation and synced shutdown.

The integrated candidate also passed 20 SMP stress rounds, bounded paging with
1,341,583,360 bytes of measured swap use and two full data-verification passes,
and Xorg software GLX/input/scanout checks. The integrated EFI device suite
passed virtio IPv4/IPv6 and audit/write/reboot-read on virtio block/SCSI, AHCI,
NVMe, xHCI and EHCI. The separate `integrated-extra-devices` suite also
exited 0: e1000e/rtl8139 IPv4/IPv6 and OHCI/UHCI audit/write/reboot-read passed.
Evidence prefixes are `integrated-smp-stress`, `integrated-swap-pressure`,
`integrated-xorg` and `integrated-devices-single`. The separate
`integrated-runtime-audio` run passed TLS, late-loaded and linked C++ runtime,
100 executable-page rewrites and ten sndiod restart/playback cycles. Host WAV
validation checked ten two-second signals, each at 479 Hz with stereo
correlation -1.000000; the guest exited successfully after synced shutdown.
`integrated-nfs` passed the loopback NFSv2/UDP, NFSv3/UDP and NFSv3/TCP
server/client checks, filtered traffic, kernel symbols, relink and clean shutdown.

Regenerated release kernels, installer, sets and exact-artifact acceptance are
still required. These focused results do not establish full protocol coverage,
exhaustive VM stress, complete debugger parity or physical router/desktop
readiness.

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
- Kernel profiling and assembly retguard are explicitly unimplemented in
  `include/profile.h` and `include/asm.h`. Userland profiling has a separate
  implementation. The upstream LoongArch LLVM backend also lacks target-specific
  return-protector lowering; assembly macros alone would not close that gap.
  These compile-time errors must not be described as a blanket
  absence of all profiling. No complete hardening-parity claim is made.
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
