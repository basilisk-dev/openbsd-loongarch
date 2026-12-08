# LoongArch ACPI hardware-test candidate

Status: the native full kernel and installer builds have passed. Matching sets
and final-image qualification are in progress. **Do not use the candidate path
below as a claim that final qualification has passed.** This status will be
updated after the exact image passes installation and installed-system tests.

## Files and scope

The planned all-sets USB image is `build/install80-loongarch64-acpi-usb.img`.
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

KVM evidence currently establishes ACPI installer boot, a graphical installer
menu, USB keyboard input, GPT/disklabel/ESP preparation, and full offline
installation with the previous sets. It does not establish physical boot,
physical DMA, GPU acceleration or laptop power management. Final matching-set
installation and four-CPU runtime qualification are pending.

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
