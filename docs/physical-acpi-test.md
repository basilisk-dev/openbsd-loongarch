# LoongArch ACPI hardware-test candidate

For a normal installable QEMU image, use the [QEMU release guide](qemu-release.md).
The diagnostic images and earlier bundled-set warnings below belong to the
physical-hardware investigation.

## Reported physical hardware results

As reported by the tester on 2026-12-17, the only physical hardware on which
this port has successfully booted is the **Loongson XB612B0_V1.2 board with a
12-core 3B6000**. It reaches userspace, but USB input does not work. This is the
desktop board discussed in the interrupt investigation below; reaching
userspace does not establish a usable physical installation.

Neither the **EA EXCELSIOR NL38-N11** nor the **ASUS XC-LS3A6M** booted
successfully. Both showed a black screen. These are failed boot reports, not
validated platforms; the cause of the black screens has not been established.

QEMU results are separate from these physical hardware reports. No other
physical board has a successful boot result recorded for this project.

## Building diagnostic kernels

Current source keeps automatic interrupt snapshots and the one-shot probe out
of the normal installer. `RAMDISK.DIAG` includes `RAMDISK` and explicitly enables
`LOONGARCH_IRQ_DIAGNOSTIC`; the hardware fixes remain enabled in both variants.
This avoids asynchronous messages interrupting normal installation prompts and
kernel-relink results. The previously published PIC32 image is unchanged.

`JOBS=8 make ramdisk-diag-kernel` builds and links
`build/kernel/RAMDISK.DIAG/bsd`. This kernel still needs an embedded filesystem;
it is not itself an installer image. The native update/check tools also accept
`--config RAMDISK.DIAG` / `--native-kernel-config RAMDISK.DIAG` and use separate
objects and `/bsd.ramdisk.diag.native`. Assemble a filesystem with
`tools/build-installer-assembly-updates.py --kernel <diagnostic-kernel>` before
using `tools/build-physical-console-diagnostic.py` to substitute its boot-only
console profile. Never substitute that profile into the shared installable
release.

## Current candidate: 32-bit chipset register accesses, 2026-12-12

Boot `build/install80-loongarch64-pic32-test.img` and try `s` followed by Enter.
This is boot-only test media: installation remains disabled, and the bundled
release sets still predate the physical fixes. Use the flashing procedure below
with this filename. Its adjacent `.img.sha256` file verifies the image.

SHA256:
`7ca2064a140e19e1fa50c85b3a4f44bc33b8e1351f03f05a702f88cc8a05251c`.

The previous image did not restore USB input. IMG_0290 showed exactly one
successful physical CPU-side probe, zero chipset device callbacks, pending
chipset requests, and live timers/userspace. The new kernel uses paired 32-bit
accesses for chipset bitmap registers, matching the register manual and Linux.
That includes the HT interrupt-message enable switch and the upper register
bank used by the integrated USB controllers. This is a plausible forwarding
fix; its effect on physical hardware is not yet established.

Validation: all 419 RAMDISK objects compiled and the final kernel linked. The
embedded diagnostic filesystem readback matched; the controller also compiled
with GENERIC.MP options. Controller delivery/probe, ACPI PCI/SCI, USB BAR and
EHCI handoff regressions passed. KVM EHCI boot passed the pinned kernel hash,
all bundled set hashes, three interrupt snapshots, exactly one virtual probe
delivery, shell input and clean shutdown. Separate KVM xHCI and OHCI smoke
runs passed actual USB key-down/up events through `wskbd`, boot-file hashes,
USB reads and clean shutdown. OHCI firmware boots from a separate read-only
virtio copy, then reads the image through OHCI. Smoke runs do not repeat all
set hashes. Logs: `build/pic32-{ehci,xhci,ohci}-{runner,test}.log`.
No QEMU instances remained after testing. Physical input is still unverified.

If input still fails, wait about 65 seconds and report the final `dispatch`,
`htmsi`, and `IRQ_PROBE` `sent`/`hits` values. On this 64-source chipset, `htmsi`
should read `ffffffffffffffff`. These now appear in the final diagnostic block;
a typed report is sufficient. If those lines are absent, report the last marker.

See [Linux comparison and physical evidence](linux-interrupt-comparison.md).

## Previous candidate: Linux-informed interrupt delivery fix, 2026-12-12

The superseded `build/install80-loongarch64-linux-irq-fix-test.img` changed
interrupt handling. It remains boot-only media with older bundled sets.

SHA256:
`accfe5c7fee051fef19af804d729ca0e4071b596750b288c2e2c5863bf416e44`.
The adjacent `.img.sha256` file is suitable for `sha256sum -c` from `build/`.

The kernel now masks level interrupts at the chipset while servicing them,
acknowledges CPU-side messages before callbacks, and clears/rearms the chipset
latch before unmasking. Edges and MSI arriving during a callback remain pending
for later delivery. Initialization supplies the complete node map and explicit
fixed chipset routing instead of relying on firmware state. Addresses and CPU
input still come from ACPI. The ACPI control interrupt (SCI) now uses the
LoongArch level/high default rather than level/low, matching Linux and the
working host readback. No USB driver was changed for this candidate.
See the [source comparison and implementation rationale](linux-interrupt-comparison.md).

Validation: 419 RAMDISK objects compiled and linked; the embedded diagnostic
filesystem readback matched. The changed controller and ACPI code also compiled with
GENERIC.MP options. `tools/check-intc-delivery.py` passed its latched-message
regressions; probe, ACPI PCI routing/SCI, USB BAR and EHCI handoff checks passed.
KVM EHCI boot passed all bundled set hashes, the pinned diagnostic-kernel hash,
three diagnostic rounds, exactly one MSI probe delivery, serial shell input,
and clean shutdown. Separate xHCI and OHCI runs verified actual USB keyboard
press/release events through `wskbd`, USB reads and boot-file hashes; their
smoke runs did not repeat all set hashes. OHCI firmware boot uses a separate
read-only virtio copy, then reads the image through OHCI USB storage.
Logs are `build/linux-irq-fix-{ehci,xhci,ohci}-{runner,test}.log`.

Physical result: IMG_0290 still showed no USB input; the CPU-side probe arrived
once but no device interrupts did. Use the current candidate and reporting
instructions at the top of this document. The one-shot probe is retained.

## Previous physical result and diagnostic image

Status (2026-12-10): `/tmp/IMG_0282.jpg` still showed no USB input. At round 3,
PIC request and in-service registers both read `0007800000010000`; these include
both EHCI sources (vectors 48 and 50). EIO pending and dispatch remain zero,
with enable masks matching software and core routes reading `01010101`.
The PCI polarity correction was insufficient. The photo shows a live timer
and userspace. Desktop remains the active target; laptop work is deferred.

### One-shot probe retained in the current candidate

The [Linux interrupt comparison](linux-interrupt-comparison.md) records source
review, working-host observations, and unresolved differences. There is no
serial adapter available; further investigation need not depend on photographs.

The previous `build/install80-loongarch64-irq-probe-test.img` introduced the
automatic test. Use the current fix candidate above for the next boot. The
test runs without keyboard input, and this remains boot-only media.

The probe itself diagnoses delivery; it does not fix USB input.
The RAMDISK reserves one unused MSI vector through the normal allocator and
sends one interrupt after the first snapshot. On physical hardware it uses the
`EXT_IOI_send` register (IOCSR `0x1140`), documented for interrupt testing in
section 11.2.3 of the
[Loongson processor manual](https://loongson.github.io/LoongArch-Documentation/Loongson-3A5000-usermanual-EN.html).
This bypasses the chipset and tests CPU-side EIO delivery. The vector remains
reserved until reboot, preventing a late probe from reaching a device handler.
The probe never polls a device handler or substitutes for USB interrupts.

`IRQ_PROBE round=3 ... source=iocsr-1140 sent=1 hits=1` would show that the
CPU-side path can deliver the injected vector; chipset forwarding would remain
the leading area to investigate. `hits=0` leaves CPU-side routing or the trigger
path unresolved. An unavailable message means the probe did not run. A probe
hit is not evidence of USB interrupt delivery, and contributes to the general
dispatch/handler counters. Snapshots additionally report EIO global status,
including pending vectors outside software-enabled banks, and PIC automatic
routing registers. These are bounded register reads, not policy changes.

Under KVM, the IOCSR VM feature selects the firmware-advertised MSI doorbell
because QEMU does not implement the physical send register. Its output says
`source=virtual-msi`. Success there verifies allocation, dispatch, the handler
and the diagnostic mechanism, but cannot validate physical `iocsr-1140` delivery.
The [QEMU EIO implementation](https://github.com/qemu/qemu/blob/master/hw/intc/loongarch_extioi.c)
and [machine implementation](https://github.com/qemu/qemu/blob/master/hw/loongarch/virt.c)
are the references for this distinction.

Read-only host Linux comparisons are retained in `build/host-pic-readback.log`
and `build/host-eio-readback.log`: PIC message delivery enabled, fixed route 1,
zero auto-routing controls and polarity, EIO pin map `02020202`, boot-core map
`01010101`, and enabled BOUNCE bits. Linux enables all EIO vectors and programs
a full identity node map; our selective masks and boot-node map differ. These
observations alone do not establish either difference as the cause. No host
controller registers were written. A host config-page read was denied and was
not pursued. A read of the older documented HT register aperture is retained
in `build/host-ht-readback.log`; its interpretation on this newer processor is
unconfirmed, so it is not used to justify a forwarding-register change.

Validation: 419 RAMDISK objects compiled and the embedded filesystem readback
matched exactly. `tools/check-intc-probe.py` exercises the actual probe code
with mocked I/O: physical and virtual trigger selection, one-shot behavior,
reserved-vector use, handler counting, unavailable features and allocation/map
failures. `build/irq-probe-ehci-runner.log` passed KVM ACPI/EHCI boot,
three diagnostic rounds, exactly one virtual MSI probe delivery (`sent=1`,
`hits=1`), timer/heartbeat and console input, USB reads, exact boot-kernel and
bundled-set hashes, and clean shutdown. The checker requires the same reserved
vector in the send and final receive reports. No QEMU remained running;
263 GiB was free. Physical probe delivery and USB input remain unvalidated.
Bundled sets remain unchanged and predate the physical-platform fixes.

## Previous PCI interrupt polarity correction

Boot `build/install80-loongarch64-pci-polarity-test.img` with the keyboard in
the same desktop port. Try `s` and Enter when the diagnostic menu appears.
If input still fails, wait about 65 seconds and photograph the `IRQ_DIAG` and
`USB_DIAG` output, including the new `pic_irr`, `pic_isr`, `polarity`,
`hw_enable`, and CPU register lines. No keyboard input is required for the
snapshots. This is boot-only media; do not install. Its adjacent `.sha256`
file records its checksum. Use the flashing procedure below with this filename.

The port incorrectly defaulted direct ACPI `_PRT` GSIs to level/low. LoongArch
LPIC receives PCI INTx as level/high, as described in the
[Linux ACPI PCI routing implementation](https://github.com/torvalds/linux/blob/master/drivers/acpi/pci_irq.c).
The corrected default applies across this architecture, without board names,
fixed device numbers or hardcoded GSIs. Explicit link-resource flags still
control their own polarity and trigger mode. SCI and non-PCI interrupt setup
are unchanged. This is a source-supported correction; physical resolution
requires this next boot.

RAMDISK snapshots additionally read the bridge request/in-service/polarity
registers, EIO hardware enable/core routing, and CPU interrupt state. The
bridge register offsets are documented in the
[Loongson 7A manual](https://loongson.github.io/LoongArch-Documentation/Loongson-7A1000-usermanual-EN.html).
These extra reads help separate a missing chipset request from CPU delivery.
They do not acknowledge interrupts or change routing, and stop after three
reports. The ECFG snapshot is taken inside a timeout callback and must be
interpreted with that callback's current interrupt priority.

Validation: the RAMDISK compiled (419 objects) and its embedded filesystem
readback matched exactly. `tools/check-acpi-pci.py` now executes the complete
actual `_PRT` selection function against mocked AML tables: direct GSIs use
level/high, link flags are preserved, and invalid routes are rejected. Existing
link-resource, CFG1/ECAM and address-window regressions also pass.
`build/pci-polarity-ehci-runner.log` records `USB_DIAGNOSTIC_OK`: KVM ACPI/EHCI
boot, all three snapshots, nonzero external interrupt dispatch, timer/heartbeat
and console-input checks, exact diagnostic-kernel and bundled-set hashes,
USB reads, and clean shutdown. The new register fields were present; the guest
PIC polarity readback was zero. No QEMU process remained after the check;
264 GiB was free. This validates virtual hardware only. Bundled release sets
still predate the physical fixes.

## Previous EIO routing bitmap correction

Boot `build/install80-loongarch64-eio-forward-test.img` on the desktop, keeping
the keyboard in the same port. Wait approximately 65 seconds, try `s` and Enter,
and photograph the `IRQ_DIAG` and `USB_DIAG` lines if input still fails. The new
IRQ snapshot adds the `bounce` bitmap readback. This is boot-only diagnostic
media; do not install. Its adjacent `.sha256` file records the checksum.

The ACPI path previously cleared all EIO BOUNCE bits. This differs from physical
Loongson initialization in the
[Linux EIO driver](https://github.com/torvalds/linux/blob/master/drivers/irqchip/irq-loongson-eiointc.c),
which sets them. The candidate enables that bitmap while preserving individual
EIO_ENABLE masks, CPU routing, PIC setup and firmware-derived topology. This is
a targeted correction to physical interrupt initialization. The subsequent
physical test showed it was insufficient to restore interrupt delivery. QEMU
success alone cannot establish the hardware's BOUNCE behavior.

Validation: the RAMDISK compiled (419 objects), and the embedded diagnostic
filesystem readback matched exactly. `build/eio-forward-ehci-runner.log` passed
KVM ACPI/EHCI boot, all three controller/IRQ snapshots, enabled-bitmap readback,
nonzero IRQ dispatches, automatic heartbeat and console input, USB reads, exact
boot-kernel and all bundled set hashes, and clean poweroff. The subsequent
physical photos showed no USB input and zero dispatches despite
the corrected bitmap readback.


## Previous USB and interrupt snapshots

Boot `build/install80-loongarch64-usb-irq-test.img` on the desktop. Wait about
65 seconds and photograph the output, including `USB_DIAG` and `IRQ_DIAG` lines.
No keyboard input is required to produce them. If possible also capture the
first snapshot around 20 seconds, since later output may scroll. Keep the
keyboard in the same port to preserve the comparison. This is boot-only media;
do not install. Use the flashing instructions below with the new filename.
The adjacent `.sha256` file contains the image checksum.

The RAMDISK-only diagnostics print three snapshots at 20-second intervals.
EHCI reports command/status/interrupt-enable/frame-index registers and schedule
addresses. The platform interrupt controller reports dispatch and handler-call
counts, enabled vectors, pending vectors, and initial PIC route/vector/mask and
EIO pin/node mapping state. These are observations, not a DMA or interrupt fix.
They do not change controller routing, address translation or enable policy.
The diagnostic callbacks only read registers and stop after three reports.

A pending EHCI completion without corresponding interrupt activity would support
an interrupt-delivery problem; controller error/halt or stalled schedules would
point toward controller/DMA investigation. Counters are snapshots rather than
an atomic trace, and no single value proves the whole path. The BIOS bootloader
can read USB through firmware without establishing OpenBSD DMA/IRQ support.

Validation: 419 RAMDISK objects compiled and embedded filesystem extraction
matched exactly. `build/usb-irq-diagnostic-runner.log` passed KVM ACPI/EHCI boot,
three actual controller/interrupt snapshots, automatic heartbeat and subsequent
console input, all existing set hashes and diagnostic-kernel hash, USB reads,
and clean poweroff. `build/usb-irq-bars-unit.log` and
`build/usb-irq-handoff-unit.log` passed the previous mapper/handoff regressions.
This validates the diagnostic mechanism with virtual hardware, not physical
USB operation. The temporary snapshots are restricted to RAMDISK_HOOKS builds.


## Previous bounded EHCI firmware handoff

Boot `build/install80-loongarch64-ehci-handoff-test.img` and photograph the last
messages if it stops. In addition to the automatic console diagnostics, the
kernel prints `ehci0: firmware handoff` and then
`ehci0: controller initialization`, distinguishing the two stages. If it reaches
the diagnostic menu, wait 15 seconds and try `s` and Enter. This is boot-only
media; included sets still predate the physical-platform fixes. The adjacent
`.sha256` file records its image hash. Use the flashing procedure below with
this filename.

The EHCI extended-capability walker previously had no bounds or cycle check.
A configuration read of all ones yields a next pointer of 0xff; the next invalid
read can return all ones again indefinitely. The host's captured PCI registers
from 0x40 onward read all ones. This supports a potential failure path but does
not prove its current HCCPARAMS points there or that the photographed stop is
inside that loop. The walker now rejects all-ones reads, out-of-range/unaligned
pointers and cycles, reports malformed data, and retains the existing bounded
BIOS-ownership wait. It does not exclude the controller.

`tools/check-ehci-handoff.py` executes the actual function against absent,
all-ones, invalid, cyclic and valid capability lists, plus the BIOS timeout.
This checks termination and normal traversal without physical register access.

Validation passed: 419 RAMDISK objects compiled; embedded diagnostic filesystem
readback is byte-identical. `build/ehci-handoff-ehci-runner.log` records KVM EFI
EHCI boot, both new progress messages, shell, USB reads/boot-file hashes and
clean shutdown. `build/ehci-handoff-xhci-runner.log` records KVM ACPI boot,
automatic timer/heartbeat/input checks, exact diagnostic kernel and all existing
set hashes, and clean shutdown. `build/ehci-handoff-unit.log` records the actual-C
walker tests. Physical resolution of the freeze is still pending.


## Previous USB BAR correction

Boot `build/install80-loongarch64-usb-bars-test.img` on the desktop. It retains
the automatic console diagnostic described below. Wait about 15 seconds, then
photograph the USB attachment lines and alive messages; try `s` and Enter.
The image's adjacent `.sha256` file records its hash. Use the flashing procedure
below with this filename. Do not install: included sets still predate the
physical-platform corrections.

The OHCI and EHCI PCI frontends requested `PCI_MAPREG_TYPE_MEM` (32-bit), but
captured host configuration space reports 64-bit BARs for both controllers
(low DWORD type bits = 4; high DWORD = 0x80). The shared PCI mapper rejects that
mismatch. The two frontends now query `pci_mapreg_type`, reject I/O BARs, and
pass the reported memory type to the mapper, as the xHCI frontend already does.
The pristine upstream files are unchanged; adaptations live in `port/sys/dev/pci`.
This corrects register mapping, but physical DMA, interrupt delivery and USB
enumeration still require the next boot. No speculative interrupt changes were
made, and the separate xHCI downstream-enumeration problem is not yet diagnosed.

Validation: 419 RAMDISK objects compiled; embedded diagnostic filesystem matched
its extraction byte-for-byte. `tools/check-usb-pci-bars.py` exercises the actual
PCI mapper with simulated captured 64-bit BAR values: the old request fails,
the hardware-reported type succeeds, registers are restored, and 32-bit mapping
still works. This is a register-level unit test, not physical controller testing.
KVM `usb-bars-xhci-*` passed ACPI boot, automatic heartbeat/input diagnostics,
all bundled set hashes, pinned kernel hash and clean shutdown. KVM
`usb-bars-ehci-*` and `usb-bars-ohci-virtio-efi-*` passed controller attachment,
USB storage enumeration/reads, boot-file hashes, shell and clean shutdown.
These virtual OHCI/EHCI controllers test existing 32-bit BAR compatibility.
The EDK2 firmware could not boot directly from OHCI (`usb-bars-ohci-*`); that
attempt was stopped and the OHCI test used virtio only for firmware boot, then
verified the files through the OHCI USB disk (`sd1`).


## Previous automatic console diagnostic

Boot `build/install80-loongarch64-console-test.img`, using the flashing procedure
below with this filename. Its adjacent `.sha256` file contains the image hash.
This is **boot-only diagnostic media**, not a refreshed release. The kernel is
the same PCI-window-corrected kernel; only the embedded `/.profile` changes.
The bundled release sets still predate that correction.

The profile bypasses the unattended-upgrade disk check, prints model/CPU/disk
inventory and USB/keyboard attachment lines, waits two seconds, and prints
`PHYSICAL_DIAG_TIMER_OK`. While awaiting a key, it prints
`PHYSICAL_DIAG_ALIVE: N` every five seconds, up to twelve times. Photograph
this output after about 15 seconds. Then press `s` and Enter; if input works,
`PHYSICAL_DIAG_INPUT_OK` appears and a shell opens. All menu choices open Shell;
this profile does not launch installation or mount any physical disk.

Interpretation: a timer marker and increasing alive count establish continuing
userspace/timer progress without proving external USB interrupt delivery.
No `ukbd`/`wskbd` attachment points to a different stage than an attached keyboard
that cannot deliver input. A stop before the timer marker needs further tracing.
The prior welcome-banner stop could be in automatic disk discovery or elsewhere;
the last printed line alone is not proof of a storage or interrupt fault.

KVM validation passed in `build/physical-console-heartbeat-runner.log`: automatic
device report, timed sleep, three five-second alive reports without input,
subsequent console input, shell, exact diagnostic kernel and existing set hashes,
and clean poweroff. This tests the diagnostic mechanism with virtual hardware;
physical USB interrupt delivery remains unknown.

The builder `tools/build-physical-console-diagnostic.py` extracts the existing
RAMDISK, requires one contiguous copy of `/.profile`, replaces its contents with
an equal-length padded diagnostic script, and verifies extraction before and
after embedding. It does not modify filesystem allocation or upstream sources.

## PCI window follow-up boot test

Use `build/install80-loongarch64-pci-window-test.img` for the next physical boot.
Its adjacent `.sha256` file records its checksum. Select **Shell**, not Install.
This image replaces only the top-level `bsd.elf` RAMDISK kernel; the original
sets and release files under `8.0/loongarch64` are intentionally unchanged and
**do not contain this fix**. It is a diagnostic boot image, not a refreshed
installable release. The EFI loader and installer filesystem are unchanged.
Use the flashing procedure below with this new filename, including `sgdisk -e`.

The photo showed BAR addresses around `0x803116a000`, whereas captured `_CRS`
describes the host window starting at `0xe8000000000`. Legacy Loongson firmware
includes a routing prefix in host windows that is absent from device BARs.
The correction derives that prefix from MCFG bits 63:40, translates resource
allocation into PCI bus coordinates, and adds the prefix back for host mappings.
It is gated on the existing Loongson MCFG layout detection and absent/zero
`PCIH`; explicit translations remain intact. No board address is hardcoded.
The convention is also implemented by
[Linux LoongArch ACPI PCI resource preparation](https://github.com/torvalds/linux/blob/master/arch/loongarch/pci/acpi.c).

The actual-C regression checks cover captured host windows, a different host
prefix, explicit translations, unchanged standard ECAM windows, and invalid
ranges. The boot log now prints each PCI memory window and its host translation.
Validation: `build/pci-window-unit.log` passed the actual-C checks;
`build/pci-window-build.log` records 419 compiled RAMDISK objects. The previous
installer filesystem was extracted, embedded in the new kernel, and extracted
again with byte-for-byte equality. `build/pci-window-usb-diagnostic-runner.log`
records `USB_DIAGNOSTIC_OK` after ACPI KVM boot, installer Shell, exact diagnostic
kernel hash, all existing set hashes, and clean poweroff. The original release
checker initially rejected the intentional mismatch between the new boot kernel
and old release `bsd.rd`; its new explicit `--diagnostic-kernel` mode checks the
replacement hash without representing this as matching-release qualification.

If boot stops again, photograph the last output. Reaching Shell and collecting
`arch -s` and `dmesg` is the next physical qualification step; resolving these
conflicts does not yet prove that all later device initialization works.

## Files and scope

The all-sets USB image is `build/install80-loongarch64-acpi-usb.img`.
Its `.img.json` companion records the image checksum, size and included release
hashes. The candidate release directory is
`build/release-acpi-candidate/8.0/loongarch64/`; it contains the kernel, EFI
loader, installer, miniroot and eight OS/X sets. The previous canonical release
under `build/release/` predates these ACPI changes.

The USB boots the native EFI loader, then the RAMDISK installer. It also holds
all sets under `8.0/loongarch64`, allowing installation without networking.
The installer uses firmware ACPI tables for platform discovery, PCI and
interrupt routing. GOP provides the firmware framebuffer console, with a
firmware-described SPCR serial console where supported. No board addresses or
CPU inventory from the development host are baked into the platform selection.

KVM evidence establishes ACPI installer boot, a graphical installer menu,
USB keyboard input, GPT/disklabel/ESP preparation, and full offline installation
of the matching regenerated sets. The installed full kernel passed multiuser
boot, native compilation, symbol checks, USB keyboard/mouse input and 20 rounds
of four-CPU COW/mapping/FP workloads, followed by clean shutdown. This does not
establish physical boot, physical DMA, GPU acceleration or laptop power management.

Image size: 2,147,483,648 bytes (2 GiB). SHA256:

```text
35483f9eab71f9395146cbd6a523ff4027fbc00b6fc2ba4c231c012a77dae9a8
```

The adjacent `.img.sha256` file is suitable for `sha256sum -c` from `build/`.
The final evidence manifest is `build/acpi-hardware-test-qualification.json`.
Principal logs are `build/acpi-final-usb-check-test.log`,
`build/acpi-final-offline-install-test.log` and
`build/acpi-final-installed-runtime-test.log`. The release-archive audit also
checked the exact native EFI loader, matching relink archive and ACPI headers.

## Write the image after final qualification

The USB is currently absent. These commands are instructions, not a record of
writing a device. Identify the removable **whole disk**, not a partition, by
size/model/serial:

```sh
lsblk -o NAME,SIZE,MODEL,SERIAL,TRAN,MOUNTPOINTS
```

Use a USB drive of at least 4 GB for the 2 GiB image.
Unmount its mounted partitions. Replace `/dev/sdX` with that verified whole
device; writing the image replaces its existing contents:

```sh
sudo dd if=build/install80-loongarch64-acpi-usb.img of=/dev/sdX bs=4M conv=fsync status=progress
sudo sgdisk -e /dev/sdX
sync
```

The `sgdisk -e` step relocates the backup GPT to the end of the actual USB.
A fixed-size image copied onto a larger drive otherwise leaves the backup GPT
at the image boundary, which strict firmware or the loader may reject. It does
not enlarge the FAT partition or change the included files. A flash tool that
already repairs the backup GPT may perform this step itself.

## First boot on each machine

Select the USB's UEFI boot entry. The loader should report `EFI_ACPI_OK` and
then the kernel should identify `mainbus0 at root: ACPI`. The FAT-only all-sets USB currently also prints
`EFI_GPT_REJECTED: invalid partition metadata` while looking for an OpenBSD FFS
partition that this USB does not contain. In the tested path it then opens
`bsd.elf` from FAT and continues; that message alone is not a boot failure.
The known installer
menu offers Install, Upgrade, Autoinstall and Shell. For the first physical
attempt, select Shell and record:

```sh
arch -s
sysctl hw.model hw.ncpu hw.ncpuonline hw.disknames
dmesg
```

`arch -s` should print `loongarch64`. The compact installer does not contain
`uname`; use `arch` here. Photograph the final visible messages if boot stops
before the shell, including the last EFI messages and any kernel panic. A
loader error should remain visible rather than deliberately powering off.

To save dmesg on the USB, identify its disk name from `hw.disknames` and its
size/partitions with `disklabel sdN`. For this image the FAT partition is `i`.
Substitute that USB disk name (not the installation target) below:

```sh
mount -t msdos -o rw,-l /dev/sdNi /mnt2
dmesg > /mnt2/dmesg-hardware.txt
sync
umount /mnt2
```

Use distinct filenames for the development host and laptop. Keep the filename
simple ASCII. After recording evidence, `halt -p` requests a clean poweroff;
physical ACPI poweroff itself still needs validation.

## Offline installation

Choose the target disk by its displayed size and identity. Whole-disk
installation replaces that target's partitioning. Choose `disk` for the sets
location, select the USB disk and partition `i` if asked, and enter
`8.0/loongarch64` for the directory. The installer supports that long FAT name.
Select the desired sets; base, comp, game, man, xbase, xfont, xserv and xshare
are supplied. These are unsigned development sets; the included SHA256 records
provide corruption checks, not an upstream release signature.

After installation, remove the USB and boot the installed disk. Record dmesg
again, plus `uname -a` and `sysctl hw.ncpuonline`. Successful RAMDISK boot alone
does not prove installed full-kernel operation.

## Physical validation limits

- No motherboard or laptop has yet passed this candidate's physical tests.
- The interrupt implementation supports one BIO, EIO and MSI domain, EIO node
  zero and boot hardware CPU IDs below four. Other topologies are rejected;
  decoding a larger firmware CPU inventory is not proof of physical SMP.
- DMA currently assumes coherent devices. Loongson DTU/IOMMU programming is not
  implemented; physical DMA behavior requires testing.
- Early GOP output is implemented. Physical AMD DRM console handoff and
  accelerated graphics are unvalidated. Intel graphics remain excluded by
  request. Driver compilation coverage is listed in `driver-coverage.csv` and
  is distinct from virtual-device tests or physical validation.
- ACPI RTC attachment, suspend/resume and laptop power-management qualification
  remain incomplete. The ACPI installer can warn to check/reset the date.
- Serial-console qualification covers the tested firmware-described 16550
  path; unusual SPCR UARTs and clocks remain unvalidated.
