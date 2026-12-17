# Installing the QEMU development release

This independent OpenBSD 8.0 LoongArch64 port is intended for testing and
contribution. The installable QEMU image includes the normal installer and all
eight base and Xenocara sets. It is separate from the older PIC32 diagnostic
image, whose menu intentionally disabled installation.

Download [v8.0-loongarch64-qemu.1](https://github.com/basilisk-dev/openbsd-loongarch/releases/tag/v8.0-loongarch64-qemu.1). Acceptance on
2026-12-17 covers fresh offline and HTTP installation, same-version upgrade,
installed EFI boot, SMP/runtime checks, virtual USB input, Xorg rendering,
audio and graphical login to the default user desktop. Exact profiles and
logs are recorded in the release's `provenance.json` and validation archive.

## Physical hardware results

The only physical hardware reported to boot successfully is the **Loongson
XB612B0_V1.2 board with a 12-core 3B6000**. It reaches userspace but **USB input
does not work**. The **EA EXCELSIOR NL38-N11** and **ASUS XC-LS3A6M** did not
boot successfully; both showed a **black screen**. These results do not qualify
any of the three machines for a usable physical installation.
They are reports from earlier test images; this new build was qualified
in QEMU, not on those physical machines.

## Download and prepare

Download `install80-loongarch64-qemu.img.gz`, its `.gz.sha256` file, and the
`.img.sha256` file from the release assets. GitHub's automatic source archives
do not contain the installer. On Linux, in the download directory:

```sh
sha256sum -c install80-loongarch64-qemu.img.gz.sha256
gzip -dk install80-loongarch64-qemu.img.gz
sha256sum -c install80-loongarch64-qemu.img.sha256
```

The expanded image is a 2 GiB raw disk image, not an ISO. It contains the sets
under `8.0/loongarch64/`. `miniroot80.img` is the small installer without sets;
the combined `install80-loongarch64-qemu.img` is the convenient offline option.
The separate release-tree archive preserves the same upstream-style paths.

Use a LoongArch Linux host with working KVM, `qemu-system-loongarch64`,
`qemu-img` and LoongArch EDK2 firmware. The firmware paths below are those on
the development host; adjust them for your distribution. These instructions
use KVM explicitly and do not qualify emulation on other host architectures.
An x86 or ARM host cannot use KVM to accelerate a LoongArch guest; the commands
below target a LoongArch host.
`kernel-irqchip=off` keeps CPU execution accelerated by KVM while QEMU handles
the interrupt controllers.
If your session lacks `/dev/kvm` access after joining the `kvm` group, start a
new login or run the QEMU command with `sg kvm -c '…'`.

Create a new target disk and a private copy of the firmware variables in a new
working directory. Keep the installer alongside them. Do this only once:

```sh
qemu-img create -f raw openbsd80.img 8G
cp /usr/share/qemu/edk2-loongarch64-vars.fd openbsd80-vars.fd
```

## Install

This profile uses one CPU, 2 GiB RAM, a VirtIO target disk, VirtIO Ethernet,
and a USB installer. The console is the terminal running QEMU.

```sh
qemu-system-loongarch64 \
  -machine virt -accel kvm,kernel-irqchip=off -cpu host \
  -m 2048 -smp 1 -nographic -monitor none \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd \
  -drive if=pflash,format=raw,file=openbsd80-vars.fd \
  -drive if=none,id=target,format=raw,file=openbsd80.img \
  -device virtio-blk-pci,drive=target,addr=2 \
  -device qemu-xhci,id=xhci,addr=6 \
  -drive if=none,id=media,format=raw,readonly=on,file=install80-loongarch64-qemu.img \
  -device usb-storage,drive=media,bus=xhci.0,bootindex=1 \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0,addr=3 \
  -object rng-random,id=rng,filename=/dev/urandom \
  -device virtio-rng-pci,rng=rng,addr=0x1e
```

At the normal installer menu, choose `i`. Configure `vio0` with IPv4
`autoconf`, choose your own account/password and timezone, and install to
`sd0`, the new 8 GiB target. For the bundled sets choose:

- Location: `disk`.
- Partition already mounted: `no`.
- Disk containing the sets: `sd1`.
- Partition: `i`.
- Path: `8.0/loongarch64`.
- Select all offered base and X sets. Accept the local development sets and
  continue without signature verification when prompted.

Booting the selected installer also works when an OpenBSD system is already
on the target disk: the loader tries the selected device before searching
other disks. Choose `u` for a same-version upgrade, or `s` for the normal
recovery shell.

The shared installer uses the normal `RAMDISK` configuration. Automatic
interrupt snapshots and probes belong to the separate `RAMDISK.DIAG`
configuration; the old `PHYSICAL_DIAG` shell-only menu is not included.

The port's sets are unsigned; the published SHA256 files provide download
integrity checks, not an OpenBSD release signature. Wait for installation and
kernel relinking to finish, then halt. Exit QEMU if it remains open.

## Boot the installed system

Run without the installer. This profile exposes four CPUs and 8 GiB RAM:

```sh
qemu-system-loongarch64 \
  -machine virt -accel kvm,kernel-irqchip=off -cpu host \
  -m 8192 -smp 4 -nographic -monitor none \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd \
  -drive if=pflash,format=raw,file=openbsd80-vars.fd \
  -drive if=none,id=root,format=raw,file=openbsd80.img \
  -device virtio-blk-pci,drive=root,addr=2,bootindex=1 \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0,addr=3 \
  -object rng-random,id=rng,filename=/dev/urandom \
  -device virtio-rng-pci,rng=rng,addr=0x1e
```

Log in with the account you created. `uname -m`, `sysctl hw.ncpuonline` and
`dmesg` show the architecture, active CPU count and attached devices. Shut down
with `shutdown -p now` before closing QEMU. The port does not yet provide a
public LoongArch package repository, so the X sets do not imply that third-party
applications are available through `pkg_add`.

## Graphical login

Install all four X sets. For a graphical QEMU window, use the installed-system
command above, replace `-nographic` with `-display gtk -serial stdio`, and add:

```sh
-device virtio-gpu-pci,addr=5 \
-device qemu-xhci,id=xhci,addr=6 \
-device usb-kbd,bus=xhci.0 -device usb-mouse,bus=xhci.0
```

Log in as root on the serial terminal and enable the normal display manager:

```sh
rcctl enable xenodm
rcctl start xenodm
```

The normal `xconsole` window receives `/dev/console` output while the display
manager runs. Use the non-root account created during installation for desktop
login. No custom `xorg.conf` is needed for this profile. Graphics use the framebuffer and
software rendering. Automated graphical-firmware tests use a private VNC socket
with these same virtual devices; the GTK frontend is an alternative way to view
the display and requires a QEMU build with GTK support.

## Reporting results

Include the release tag, image checksum, QEMU version, complete command line,
and console output. Record whether failure occurred before the installer,
during set extraction, or after booting the installed disk. For physical
reports, also include the exact board model and firmware version. Driver
compilation, virtual-device tests, and physical-device validation are separate
claims; see [driver coverage](driver-coverage.md).

Contributors can [repeat the automated installation and runtime checks](qemu-validation.md)
using the downloaded image and release tree.
