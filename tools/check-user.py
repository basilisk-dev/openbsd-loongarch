#!/usr/bin/env python3
"""Execute the native ABI fixture and require a guest-originated poweroff."""
import argparse
import fcntl
from collections import Counter
import json
import socket
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import tempfile
import time
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('image', nargs='?', type=Path)
parser.add_argument('--accel', choices=('tcg', 'kvm'), default='kvm',
                    help='QEMU accelerator (default: kvm); KVM uses the host CPU and requires /dev/kvm access')
parser.add_argument('--filesystem-media', type=Path, help='directory containing FAT and ISO fixture disks')
parser.add_argument('--save-fat-image', type=Path, help='preserve the filesystem fixture FAT disk')
parser.add_argument('--storage-phase', choices=['audit','write','read'])
parser.add_argument('--require-installer-md', action='store_true', help='require LoongArch installer disk setup hook checks')
parser.add_argument('--require-crunchgen', action='store_true', help='require the init fixture multicall utility checks')
parser.add_argument('--require-root-fsck', action='store_true', help='audit the crypto fixture root filesystem before running clients')
parser.add_argument('--require-auto-root', action='store_true', help='require boot without root/swap selection prompts')
parser.add_argument('--require-efi-ffs-version', type=int, choices=(1, 2), help='require the loader to read the specified FFS format')
parser.add_argument('--require-efi-ffs', action='store_true', help='require kernel loading from FFS')
parser.add_argument('--require-efi-entropy', action='store_true', help='provide virtio RNG to firmware and require seeded kernel boot')
parser.add_argument('--preceding-disk', type=Path, help='attach a read-only virtio disk before the root to test disk identity')
parser.add_argument('--ramdisk-root', action='store_true', help='boot an embedded init fixture without a separate root disk')
parser.add_argument('--disk-bridge', action='store_true', help='place the virtio root disk behind a PCIe root port')
parser.add_argument('--disk-readonly', action='store_true', help='prevent guest and firmware writes to the root fixture')
parser.add_argument('--efi-boot-root', action='store_true', help='boot EFI from the test root disk itself')
parser.add_argument('--efi-media', type=Path, help='boot loader/kernel from this read-only GPT disk using EDK2')
parser.add_argument('--gdb-wait', action='store_true', help='leave CPUs stopped until the debugger resumes them')
parser.add_argument('--gdb-socket', type=Path, help='optional local UNIX socket for kernel debugging')
parser.add_argument('--cpus', type=int, choices=(1, 2, 4), default=1,
                    help='exposed QEMU CPUs; kernel scheduling support is separate')
parser.add_argument('--efi-multiuser-crypto', action='store_true',
                    help='run the dedicated EFI crypto fixture through /etc/rc')
parser.add_argument('--require-secondary-hatch', action='store_true',
                    help='require real-kernel secondary wait-loop entry on every AP')
parser.add_argument('--kernel', type=Path, default=root/'build/kernel/BRINGUP/bsd', help='kernel ELF image to boot')
parser.add_argument('--require-high-bars', action='store_true', help='enable high PCI MMIO and require mapped 64-bit BARs above 4 GiB')
parser.add_argument('--log-prefix', help='independent console/QMP log filename prefix')
parser.add_argument('--save-image', type=Path, help='preserve the final disk, including on test failure')
parser.add_argument('--library-sources', '--source-image', dest='library_sources', type=Path, help='read-only source/update disk for native builds')
parser.add_argument('--native-kernel-profile', action='store_true', help='require a profiling native kernel configuration marker')
parser.add_argument('--native-kernel-config', choices=('BRINGUP', 'RAMDISK', 'RAMDISK.DIAG', 'GENERIC', 'GENERIC.MP', 'DRIVERS', 'DRIVERS.GPU', 'SERVICES', 'DEBUGGER'), default='BRINGUP', help='expected configuration for a native kernel build')
parser.add_argument('--require-perl-export', action='store_true', help='also require a packaged native Perl runtime')
parser.add_argument('--require-compiler-runtime', action='store_true', help='require native runtime rebuild and TLS/C++/cache qualification')
parser.add_argument('--require-compiler-self-rebuild', action='store_true', help='also require native compiler installation and clean self-rebuild evidence')
parser.add_argument('--require-libc-jump', action='store_true', help='also require native libc FPU jump regressions')
library_checks = parser.add_mutually_exclusive_group()
library_checks.add_argument('--require-native-ldso', action='store_true', help='require native loader rebuild and upstream loader regressions')
library_checks.add_argument('--require-dns-rebuild', action='store_true', help='require native DNS configure and rebuild checks')
library_checks.add_argument('--require-base-regress', action='store_true', help='require upstream libc and pthread regression suite checks')
library_checks.add_argument('--require-installer-assembly', action='store_true', help='require native installer filesystem assembly and chroot checks')
library_checks.add_argument('--require-installer-support', action='store_true', help='require native installer image tools, data and embedding checks')
library_checks.add_argument('--require-native-installer', action='store_true', help='require native release installer utility build and dispatcher checks')
library_checks.add_argument('--require-compiler-import', action='store_true', help='require imported compiler/runtime qualification and retained world prerequisites')
library_checks.add_argument('--require-native-compiler', action='store_true', help='require compiler self-build and runtime checks from a retained disk')
library_checks.add_argument('--require-native-efi', action='store_true', help='require native EFI loader build and installation')
library_checks.add_argument('--require-native-kernel', action='store_true', help='require a completed native kernel link from a retained disk')
library_checks.add_argument('--require-native-world', action='store_true', help='require full release build checks from a retained disk')
library_checks.add_argument('--require-binary-tools', action='store_true', help='require native binary utility build and ELF runtime checks')
library_checks.add_argument('--require-release-sets', action='store_true', help='require installation archive inventory and checksum checks')
library_checks.add_argument('--require-release-stage', action='store_true', help='require staged release file-manifest validation')
library_checks.add_argument('--require-native-perl', action='store_true', help='require native Perl build and runtime checks from a retained disk')
library_checks.add_argument('--require-native-csu', action='store_true', help='require native startup-object checks')
library_checks.add_argument('--require-native-libc', action='store_true', help='require native libc build and runtime checks')
library_checks.add_argument('--require-native-pthread', action='store_true', help='require native pthread build and runtime checks')
parser.add_argument('--memory-mib', type=int, help='override QEMU guest RAM in MiB')
parser.add_argument('--network-ipv6', action='store_true', help='exercise IPv6 TCP on the network fixture')
parser.add_argument('--network-port', type=int)
parser.add_argument('--network-dhcp', action='store_true', help='obtain IPv4 configuration with release dhcpleased')
parser.add_argument('--nic-device', choices=['virtio', 'e1000', 'e1000e', 'rtl8139'], default='virtio')
parser.add_argument('--entropy', action='store_true')
parser.add_argument('--entropy-wait-seconds', type=int, default=32,
                    help='RNG observation interval: 32 for BRINGUP, 490 for GENERIC (default: 32)')
parser.add_argument('--entropy-devices', type=int, default=1, choices=range(1, 25))
parser.add_argument('--require-interrupt', choices=['intx', 'msi', 'msix'])
parser.add_argument('--virtio-intx', action='store_true')
parser.add_argument('--usb-controller', choices=('xhci', 'ehci', 'ohci', 'uhci'), default='xhci', help='USB PCI controller for storage tests')
parser.add_argument('--usb2', action='store_true', help='disable xHCI SuperSpeed ports for USB storage')
parser.add_argument('--disk-device', choices=['virtio', 'vioscsi', 'ahci', 'nvme', 'usb'], default='virtio')
parser.add_argument('--kernel-irqchip', choices=('on', 'off'), default='on',
                    help='KVM interrupt-controller location; CPU acceleration remains KVM')
parser.add_argument('--require-retained-compiler', action='store_true',
                    help='validate retained compiler binaries without claiming a new compiler build')
args = parser.parse_args()
if args.require_retained_compiler and (not args.require_native_compiler or args.require_compiler_self_rebuild):
    parser.error('--require-retained-compiler requires --require-native-compiler and excludes self-rebuild')
if args.gdb_wait and not args.gdb_socket:
    parser.error('--gdb-wait requires --gdb-socket')
if args.kernel_irqchip == 'off' and args.accel != 'kvm':
    parser.error('--kernel-irqchip off requires --accel kvm')
if args.require_libc_jump and not args.require_native_libc:
    parser.error('--require-libc-jump requires --require-native-libc')
if args.require_compiler_runtime and not args.require_native_compiler:
    parser.error('--require-compiler-runtime requires --require-native-compiler')
if args.require_compiler_self_rebuild and not args.require_native_compiler:
    parser.error('--require-compiler-self-rebuild requires --require-native-compiler')
network_interface = {'virtio': 'vio0', 'e1000': 'em0', 'e1000e': 'em0',
                     'rtl8139': 're0'}[args.nic_device]
if args.accel == 'kvm':
    # Fail before copying a potentially large native-build disk. Do not silently
    # fall back to TCG: callers must know which accelerator they are validating.
    try:
        fd = os.open('/dev/kvm', os.O_RDWR | os.O_CLOEXEC)
        try:
            version = fcntl.ioctl(fd, 0xAE00, 0)  # KVM_GET_API_VERSION
        finally:
            os.close(fd)
    except OSError as error:
        parser.error(f'KVM unavailable: {error}')
    if version != 12:
        parser.error(f'unsupported KVM API version: {version}')
if args.require_crunchgen and (args.image is None or args.image.stem != 'init-test'):
    parser.error('--require-crunchgen requires the init fixture')
if args.save_fat_image and not args.filesystem_media:
    parser.error('--save-fat-image requires --filesystem-media')
if args.filesystem_media and (args.library_sources or args.storage_phase or args.network_port or args.entropy or args.disk_device != 'virtio'):
    parser.error('--filesystem-media requires the dedicated virtio filesystem fixture')
if args.network_dhcp and not args.network_port:
    parser.error('--network-dhcp requires --network-port')
if args.nic_device != 'virtio' and not args.network_port:
    parser.error('--nic-device requires --network-port')
if args.network_ipv6 and not args.network_port:
    parser.error('--network-ipv6 requires --network-port')
if args.log_prefix is not None and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.log_prefix):
    parser.error('--log-prefix must be a filename prefix without directory separators')
if args.memory_mib is not None and args.memory_mib < 128:
    parser.error('--memory-mib must be at least 128')
if (args.require_native_ldso or args.require_dns_rebuild or args.require_base_regress or args.require_installer_assembly or args.require_installer_support or args.require_native_installer or args.require_native_libc or args.require_native_csu or args.require_native_pthread or args.require_native_perl or args.require_native_world or args.require_native_kernel or args.require_native_efi or args.require_native_compiler or args.require_compiler_import or args.require_binary_tools or args.require_release_stage or args.require_release_sets) and not args.library_sources:
    parser.error('native build checks require --source-image/--library-sources')
if (args.native_kernel_config != 'BRINGUP' or args.native_kernel_profile) and not args.require_native_kernel:
    parser.error('--native-kernel-config requires --require-native-kernel')
if args.require_perl_export and not args.require_native_perl:
    parser.error('--require-perl-export requires --require-native-perl')
if args.library_sources and (args.storage_phase or args.network_port or args.entropy or args.disk_device != 'virtio'):
    parser.error('--library-sources requires the dedicated virtio native-library fixture')
if not 32 <= args.entropy_wait_seconds <= 3600:
    parser.error('--entropy-wait-seconds must be between 32 and 3600')
if args.entropy_wait_seconds != 32 and not args.entropy:
    parser.error('--entropy-wait-seconds requires --entropy')
if args.entropy_devices != 1 and not args.entropy:
    parser.error('--entropy-devices requires --entropy')
if args.ramdisk_root:
    if (args.image is None or args.image.stem != 'init-test' or
            args.disk_device != 'virtio' or args.disk_bridge or args.preceding_disk or
            args.efi_boot_root or args.library_sources or
            args.filesystem_media or args.storage_phase or args.save_image or
            args.require_root_fsck or args.require_interrupt or args.virtio_intx):
        parser.error('--ramdisk-root requires the embedded init fixture; EFI may use --efi-media')
    args.require_auto_root = True
if args.disk_bridge and (args.disk_device != 'virtio' or args.preceding_disk or args.require_high_bars):
    parser.error('--disk-bridge requires a virtio disk without preceding disks or high-BAR assertions')
if args.virtio_intx and args.disk_device != 'virtio':
    parser.error('--virtio-intx requires --disk-device virtio')
if args.usb_controller != 'xhci' and (args.disk_device != 'usb' or args.usb2):
    parser.error('--usb-controller requires USB storage and cannot be combined with --usb2')
if args.usb2 and args.disk_device != 'usb':
    parser.error('--usb2 requires --disk-device usb')
if args.preceding_disk and (args.disk_device not in ('virtio', 'vioscsi') or args.library_sources or args.entropy or
        args.storage_phase or args.filesystem_media or args.network_port or args.require_interrupt):
    parser.error('--preceding-disk supports only virtio block/SCSI root-selection fixtures')
if args.efi_boot_root and args.efi_media:
    parser.error('--efi-boot-root and --efi-media are mutually exclusive')
efi_boot = bool(args.efi_media or args.efi_boot_root)
root_unit = 1 if args.efi_media and args.disk_device == 'usb' else 0
if args.preceding_disk:
    root_unit += 1
root_disk = 'rd0' if args.ramdisk_root else f'sd{root_unit}'
log_name = 'user' if args.image is None else {
    'gpu-test': 'gpu', 'kernel-native-test': 'kernel-native', 'kernel-config-test': 'kernel-config', 'perl-test': 'perl', 'bootstrap-tools-test': 'bootstrap-tools', 'world-build-test': 'world-build', 'crypto-tools-test': 'crypto-tools', 'tls-test': 'tls', 'crypto-test': 'crypto', 'gpt-newfs-test': 'newfs', 'newfs-test': 'newfs', 'vnd-test': 'vnd', 'tcpdump-test': 'tcpdump', 'bpf-test': 'bpf', 'pty-test': 'pty', 'compiler-build-test': 'compiler-build', 'makedev-test': 'makedev', 'installboot-test': 'installboot', 'futex-test': 'futex', 'extent-test': 'extent', 'ipc-test': 'ipc', 'smp-test': 'smp', 'memory-test': 'memory', 'csu-test': 'csu', 'shell-test': 'shell', 'init-test': 'init', 'math-test': 'math',
    'login-test': 'login', 'dynamic-test': 'dynamic', 'pie-test': 'pie', 'pthread-test': 'pthread', 'balloon-test': 'balloon', 'rtc-test': 'rtc', 'hid-test': 'hid', 'utils-test': 'utils', 'kvm-test': 'kvm', 'archive-test': 'archive', 'native-make-test': 'native-make', 'sdk-test': 'sdk', 'cxx-test': 'cxx', 'cxx-shared-test': 'cxx-shared', 'vector-test': 'vector', 'tablegen-test': 'tablegen', 'toolchain-test': 'toolchain', 'build-tools-test': 'build-tools'
}.get(args.image.stem, 'libc')
if args.library_sources:
    log_name = 'native-libraries'
if args.storage_phase:
    log_name = 'storage-' + args.storage_phase
if args.disk_device != 'virtio' and args.storage_phase:
    storage_name = args.disk_device
    if args.disk_device == 'usb':
        storage_name = ('usb2' if args.usb2 else 'usb') if args.usb_controller == 'xhci' else args.usb_controller
    log_name = storage_name + '-' + log_name
if args.filesystem_media:
    log_name = 'filesystems'
if args.network_port:
    log_name = 'network'
if args.entropy:
    log_name = 'entropy' if args.entropy_devices == 1 else 'entropy-many'
log_prefix = 'dns-rebuild' if args.require_dns_rebuild else 'compiler-import' if args.require_compiler_import else 'native-ldso' if args.require_native_ldso else 'base-regress' if args.require_base_regress else 'release-sets' if args.require_release_sets else 'release-stage' if args.require_release_stage else 'binary-tools' if args.require_binary_tools else 'installer-assembly' if args.require_installer_assembly else 'installer-support' if args.require_installer_support else 'native-installer' if args.require_native_installer else 'compiler-resumed' if args.require_native_compiler else 'native-efi' if args.require_native_efi else 'native-kernel-relinked' if args.require_native_kernel else 'world-resumed' if args.require_native_world else 'native-perl' if args.require_native_perl else 'native-pthread' if args.require_native_pthread else 'native-libc' if args.require_native_libc else 'native-csu' if args.require_native_csu else log_name
if args.network_ipv6:
    log_prefix = 'network6'
log_prefix = args.log_prefix or ('ramdisk' if args.ramdisk_root else log_prefix)
memory_mib = args.memory_mib or (8192 if args.require_native_ldso or args.require_dns_rebuild or args.require_base_regress or args.require_installer_assembly or args.require_installer_support or args.require_native_installer or args.require_native_compiler or args.require_compiler_import or args.require_binary_tools or args.require_release_stage or args.require_release_sets or args.require_native_world or args.require_native_kernel or log_name in ('compiler-build', 'memory', 'world-build', 'perl', 'kernel-native') else 1024 if log_name in ('toolchain', 'build-tools', 'native-libraries') else 512)
interactive = log_name in ('smp', 'gpu', 'compiler-build', 'makedev', 'installboot', 'futex', 'extent', 'newfs', 'vnd', 'tcpdump', 'bpf', 'pty', 'filesystems', 'ipc', 'kernel-native', 'kernel-config', 'perl', 'bootstrap-tools', 'world-build', 'crypto-tools', 'tls', 'crypto', 'memory', 'init', 'network', 'math', 'login', 'dynamic', 'pie', 'pthread', 'entropy', 'entropy-many', 'balloon', 'rtc', 'hid', 'utils', 'kvm', 'archive', 'native-make', 'sdk', 'cxx', 'cxx-shared', 'vector', 'tablegen', 'toolchain', 'build-tools', 'native-libraries') or args.storage_phase is not None
with tempfile.TemporaryDirectory(prefix="loong-root-") as tmp, \
        tempfile.TemporaryDirectory(prefix="qemu-disk-", dir=root / "build") as disk_tmp:
    # Keep large guest disks off /tmp, which may be a small RAM-backed filesystem.
    disk = Path(disk_tmp) / "root.img"
    if not args.ramdisk_root:
        # Preserve zero-filled free space instead of allocating the full guest
        # disk size on the host. Reflink when the host filesystem supports it.
        subprocess.run(['cp', '--reflink=auto', '--sparse=always', '--',
                        str(args.image if args.image else root / "build/user-test.img"),
                        str(disk)], check=True)
    endpoint = str(Path(tmp) / "qmp")
    events = []
    cmd = [args.qemu,
           "-machine", "virt,highmem-mmio=on" if args.require_high_bars else "virt", "-accel", f"kvm,kernel-irqchip={args.kernel_irqchip}" if args.accel == "kvm" else args.accel, "-cpu", "host" if args.accel == 'kvm' else "la464", "-m", f"{memory_mib}M",
           "-smp", str(args.cpus), "-nographic", "-monitor", "none", "-nic", "none",
           "-no-reboot", "-S", "-qmp", f"unix:{endpoint},server=on,wait=off", "-kernel", str(args.kernel.resolve()),
           "-drive", f"file={disk},format=raw,if=none,id=disk" + (",readonly=on" if args.disk_readonly else ""),
           "-device", "virtio-blk-pci,drive=disk,addr=2"]
    if args.ramdisk_root:
        del cmd[-4:]  # No drive or virtio disk device.
    if args.disk_bridge:
        cmd[-2:] = ['-device', 'pcie-root-port,id=bridge,addr=1,chassis=1',
                     '-device', 'virtio-blk-pci,drive=disk,bus=bridge,addr=0']
    if args.disk_device == 'vioscsi':
        cmd[-2:] = ['-device', 'virtio-scsi-pci,id=scsi,addr=2',
                     '-device', 'scsi-hd,drive=disk,bus=scsi.0,scsi-id=' +
                     ('1' if args.preceding_disk else '0')]
    if args.disk_device == 'ahci':
        cmd[-2:] = ['-device', 'ich9-ahci,id=ahci,addr=2',
                     '-device', 'ide-hd,drive=disk,bus=ahci.0']
    if args.disk_device == 'nvme':
        cmd[-2:] = ['-device', 'nvme,drive=disk,serial=loongarch-test,addr=2']
    if args.disk_device == 'usb':
        usb_device = {'xhci': 'qemu-xhci', 'ehci': 'usb-ehci', 'ohci': 'pci-ohci', 'uhci': 'piix3-usb-uhci'}[args.usb_controller]
        cmd[-2:] = ['-device', usb_device + ',id=usbctl,addr=2' + (',p3=0' if args.usb2 else ''),
                     '-device', 'usb-storage,drive=disk,bus=usbctl.0']
    if args.efi_boot_root:
        cmd[-1] += ',bootindex=1'
    if args.virtio_intx:
        cmd[-1] += ',vectors=0'
    if args.preceding_disk:
        cmd += ['-drive', f'file={args.preceding_disk.resolve()},format=raw,if=none,id=preceding,readonly=on',
                '-device', ('scsi-hd,drive=preceding,bus=scsi.0,scsi-id=0,bootindex=0'
                    if args.disk_device == 'vioscsi' else
                    'virtio-blk-pci,drive=preceding,addr=1,bootindex=0')]
    if args.filesystem_media:
        fat_disk = Path(disk_tmp) / 'fat.img'
        shutil.copyfile(args.filesystem_media / 'fat.img', fat_disk)
        cmd += ['-drive', f'file={fat_disk},format=raw,if=none,id=fat',
                '-device', 'virtio-blk-pci,drive=fat,addr=3',
                '-drive', f'file={(args.filesystem_media / "iso.img").resolve()},format=raw,if=none,id=iso,readonly=on',
                '-device', 'virtio-blk-pci,drive=iso,addr=4']
    if args.library_sources:
        cmd += ['-drive', f'file={args.library_sources.resolve()},format=raw,if=none,id=sources,readonly=on',
                '-device', 'virtio-blk-pci,drive=sources,addr=3']
    if efi_boot:
        # USB attaches after the EFI disk; root_unit accounts for this ordering.
        index = cmd.index('-kernel')
        del cmd[index:index+2]
        variables = Path(disk_tmp)/'vars.fd'
        shutil.copyfile('/usr/share/qemu/edk2-loongarch64-vars.fd', variables)
        cmd += ['-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/qemu/edk2-loongarch64-code.fd',
                '-drive', f'if=pflash,format=raw,file={variables}']
        if args.efi_media:
            cmd += ['-drive', f'if=none,id=efi,format=raw,readonly=on,file={args.efi_media.resolve()}',
                '-device', 'virtio-blk-pci,drive=efi,addr=0x1f,bootindex=1']
    if args.require_efi_entropy:
        assert efi_boot, '--require-efi-entropy requires EFI boot'
        cmd += ['-object', 'rng-random,id=efirng,filename=/dev/urandom',
                '-device', 'virtio-rng-pci,rng=efirng,addr=0x1e']
    if interactive and log_name != 'login' and not efi_boot:
        cmd += ["-append", "-s"]
    if args.network_port:
        netdev = "user,id=net0" + (",ipv4=on,ipv6=on,ipv6-net=fec0::/64,ipv6-host=fec0::2" if args.network_ipv6 else "")
        cmd += ["-netdev", netdev, "-device",
                ("virtio-net-pci" if args.nic_device == "virtio" else args.nic_device) + ",netdev=net0,addr=3"]
    if args.entropy:
        trace = root / f'build/{log_prefix}-trace.log'
        trace.unlink(missing_ok=True)
        trace_events = Path(tmp) / 'trace-events'
        trace_events.write_text('virtio_rng_*\nloongarch_msi_set_irq\n')
        for number in range(args.entropy_devices):
            cmd += ['-object', f'rng-random,id=rng{number},filename=/dev/urandom',
                    '-device', f'virtio-rng-pci,rng=rng{number},addr={number + 4:x}']
        cmd += ['-trace', f'events={trace_events},file={trace}']
    if log_name == 'balloon':
        cmd += ['-device', 'virtio-balloon-pci,addr=5']
    if log_name == 'rtc':
        cmd += ['-rtc', 'base=2028-02-29T12:34:56,clock=host']
    if log_name == 'hid':
        cmd += ['-device', 'qemu-xhci,id=xhci,addr=6',
                '-device', 'usb-kbd,id=kbd,bus=xhci.0', '-device', 'usb-mouse,id=mouse,bus=xhci.0']
    if log_name == 'gpu':
        cmd += ['-device', 'virtio-gpu-pci,addr=3']
    if args.gdb_socket:
        cmd += ['-gdb', f'unix:{args.gdb_socket.resolve()},server=on,wait=off']
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, bufsize=0)
    sock = socket.socket(socket.AF_UNIX)
    deadline = time.monotonic() + 5
    while True:
        try:
            sock.connect(endpoint)
            break
        except (FileNotFoundError, ConnectionRefusedError):
            if proc.poll() is not None or time.monotonic() > deadline:
                proc.kill()
                proc.wait()
                raise RuntimeError("QMP did not start")
            time.sleep(0.02)
    sock.settimeout(5)
    stream = sock.makefile("rb")
    assert "QMP" in json.loads(stream.readline())
    sock.sendall(b'{"execute":"qmp_capabilities"}\n')
    assert "return" in json.loads(stream.readline())
    if not args.gdb_wait:
        sock.sendall(b'{"execute":"cont"}\n')
    output = b""
    prompts = [(rb"root device[^\r\n]*: $", (root_disk+"a\n").encode()),
               (rb"swap device[^\r\n]*: $", b"\n")]
    if args.require_auto_root:
        prompts = []
    if interactive:
        prompts += [(rb"Enter pathname of shell or RETURN for sh: $", b"\n"),
                    (rb"(?:^|[\r\n])# $",
                     b"test \"$PPID\" -eq 1 && /bin/sh /etc/shell-check.sh && /usr/bin/printf 'RELEASE_INIT_OK\\n' && /sbin/halt -p\n")]
    if log_name == 'init':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"test \"$PPID\" -eq 1 && /usr/bin/uname -sm && /bin/sh /etc/shell-check.sh && /usr/bin/printf 'RELEASE_INIT_OK\\n' && /sbin/halt -p\n")
    if args.ramdisk_root:
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"test \"$PPID\" -eq 1 && /bin/sh /etc/ramdisk-check.sh && /usr/bin/printf 'RELEASE_INIT_OK\\n' && /sbin/halt -p\n")
    if args.storage_phase:
        prompts[-1] = (rb"(?:^|[\r\n])# $",
            f"/bin/sh /etc/storage-check.sh {args.storage_phase} {root_disk} && /sbin/halt -p\n".encode())
    if args.network_port:
        prompts[-1] = (rb"(?:^|[\r\n])# $",
            f"/bin/sh /etc/network-check.sh {args.network_port} {'ipv6' if args.network_ipv6 else 'ipv4'} {network_interface} {'dhcp' if args.network_dhcp else 'static'} && /sbin/halt -p\n".encode())
    if log_name == 'kernel-native':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/kernel-native-check.sh && /sbin/halt -p\n")
    if log_name == 'kernel-config':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/kernel-config-check.sh && /sbin/halt -p\n")
    if log_name == 'perl':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/perl-check.sh && /sbin/halt -p\n")
    if log_name == 'bootstrap-tools':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/bootstrap-tools-check.sh && /sbin/halt -p\n")
    if log_name == 'world-build':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/world-build.sh && /sbin/halt -p\n")
    if log_name == 'crypto-tools':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/crypto-tools-check.sh && /sbin/halt -p\n")
    if log_name == 'tls':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/tls-static && /bin/tls-shared && /sbin/halt -p\n")
    if log_name == 'smp':
        prompts[-1] = (rb'(?:^|[\r\n])# $', f'/bin/smp-check {args.cpus} && /sbin/halt -p\n'.encode())
    if log_name == 'crypto':
        audit = f"/sbin/fsck_ffs -fn /dev/r{root_disk}a && " if args.require_root_fsck else ""
        prompts[-1] = (rb"(?:^|[\r\n])# $", (audit + "/bin/crypto-static && /bin/crypto-shared && /sbin/halt -p\n").encode())
    if log_name == 'gpu':
        prompts[-1] = (rb'(?:^|[\r\n])# $', b'/bin/gpu-check && /sbin/halt -p\n')
    if log_name == 'filesystems':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/filesystems-check.sh && /sbin/halt -p\n")
    if log_name == 'newfs':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/newfs-check.sh && /sbin/halt -p\n")
    if log_name == 'vnd':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/vnd-check.sh && /sbin/halt -p\n")
    if log_name == 'tcpdump':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/tcpdump-check.sh && /sbin/halt -p\n")
    if log_name == 'bpf':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/sbin/ifconfig lo0 inet 127.0.0.1 up && /bin/bpf-check && /sbin/halt -p\n")
    if log_name == 'pty':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/sbin/mount -u -w / && /bin/pty-check && /sbin/halt -p\n")
    if log_name == 'compiler-build':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/compiler-build.sh\n")
    if log_name == 'makedev':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/makedev-check.sh\n")
    if log_name == 'installboot':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/installboot-check.sh\n")
    if log_name == 'extent':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/extent-check.sh\n")
    if log_name == 'futex':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/futex-check.sh\n")
    if log_name == 'ipc':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/sbin/mount -u -w / && /bin/ipc-check && /sbin/halt -p\n")
    if log_name == 'memory':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/memory-check && /sbin/halt -p\n")
    if log_name == 'math':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/math-check && /sbin/halt -p\n")
    if log_name in ('dynamic', 'pie'):
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/dynamic-check.sh && /sbin/halt -p\n")
    if log_name == 'pthread':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/pthread-check && /sbin/halt -p\n")
    if args.entropy:
        prompts[-1] = (rb"(?:^|[\r\n])# $", (b"/bin/sleep %d && /usr/bin/printf 'ENTROPY_WAIT_OK\\n' && /sbin/halt -p\n" % args.entropy_wait_seconds))
    if log_name == 'login':
        prompts[-2:] = [(rb"login: $", b"root\n"),
            (rb"Password: ?$", b"wrong-test-password\n"),
            (rb"login: $", b"root\n"),
            (rb"Password: ?$", b"loongarch-test\n"),
            (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/login-check.sh && /sbin/halt -p\n")]
    if log_name == 'balloon':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/balloon-check && /sbin/halt -p\n")
    if log_name == 'rtc':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/rtc-check && /sbin/halt -p\n")
    if log_name == 'hid':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/hid-check && /sbin/halt -p\n")
    if log_name == 'utils':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/utils-check.sh && /sbin/halt -p\n")
    if log_name == 'toolchain':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/toolchain-check.sh && /sbin/halt -p\n")
    if log_name == 'tablegen':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/tablegen-check.sh && /sbin/halt -p\n")
    if log_name == 'native-libraries':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b'ulimit -d 786432 && mount -u -w / && (test -b /dev/sd1a || (printf \'#include <sys/types.h>\\n#include <sys/stat.h>\\n#include <sys/disklabel.h>\\n#include <errno.h>\\nint main(void) { return mknod("/dev/sd1a", S_IFBLK|0600, makedev(4,DISKMINOR(1,0))) && errno != EEXIST; }\\n\' > /tmp/source-device.c && cc /tmp/source-device.c -o /tmp/source-device && /tmp/source-device)) && mkdir -p /mnt && mount -r /dev/sd1a /mnt && /bin/sh /mnt/check.sh && /sbin/halt -p\n')
    if log_name == 'build-tools':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/build-tools-check.sh && /sbin/halt -p\n")
    if log_name == 'vector':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/vector-check && /sbin/halt -p\n")
    if log_name in ('cxx', 'cxx-shared'):
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/cxx-check && /sbin/halt -p\n")
    if log_name == 'sdk':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sdk-check && /sbin/halt -p\n")
    if log_name == 'native-make':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/native-make-check.sh && /sbin/halt -p\n")
    if log_name == 'archive':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/archive-check.sh && /sbin/halt -p\n")
    if log_name == 'kvm':
        prompts[-1] = (rb"(?:^|[\r\n])# $", b"/bin/sh /etc/kvm-check.sh && /sbin/halt -p\n")
    hid_round = 0
    hid_removed = False
    hid_added = False
    hid_reopened = False
    rtc_done = False
    balloon_done = False
    def qmp(execute, arguments=None):
        request = {'execute': execute, 'id': execute}
        if arguments is not None:
            request['arguments'] = arguments
        sock.sendall(json.dumps(request).encode() + b'\n')
        while True:
            reply = json.loads(stream.readline())
            events.append(reply)
            if reply.get('id') == execute:
                assert 'error' not in reply, reply
                return reply['return']

    high_bars_checked = False
    stage = 0
    console_log = (root / f"build/{log_prefix}-test.log").open("wb", buffering=0)
    gpu_captured = False
    try:
        # Full native libraries compile normal, profiled and PIC variants under TCG.
        deadline = time.monotonic() + (1800 if args.require_compiler_import else 600 if log_name == 'kernel-config' else 300 if log_name == 'bootstrap-tools' else 14400 if log_name in ('perl', 'kernel-native') else 86400 if (args.require_native_ldso or args.require_dns_rebuild or args.require_base_regress or args.require_installer_assembly or args.require_installer_support or args.require_native_installer or args.require_native_compiler or args.require_compiler_import or args.require_binary_tools or args.require_release_stage or args.require_release_sets or args.require_native_world or log_name in ('compiler-build', 'world-build')) else 120 if log_name == 'smp' else 900 if log_name == 'memory' else 14400 if (args.require_native_libc or args.require_native_perl or args.require_native_kernel) else 7200 if log_name == 'native-libraries' else 1800 if log_name in ('toolchain', 'build-tools') else 600 if log_name == 'tablegen' else 180 if log_name == 'newfs' else 90 if args.network_dhcp else args.entropy_wait_seconds + 45 if args.entropy else 45 if interactive else 15) + (60 if efi_boot else 0)
        while time.monotonic() < deadline:
            if not select.select([proc.stdout], [], [], 0.1)[0]:
                continue
            chunk = os.read(proc.stdout.fileno(), 65536)
            if not chunk:
                break
            output += chunk
            console_log.write(chunk)
            if stage < len(prompts) and re.search(prompts[stage][0], output):
                if args.require_high_bars and stage == len(prompts) - 1:
                    pci = qmp('query-pci')
                    (root / f"build/{log_prefix}-pci.json").write_text(
                        json.dumps(pci, indent=2) + '\n')
                    regions = [region for bus in pci for dev in bus['devices']
                               for region in dev['regions']
                               if region.get('mem_type_64') and region['address'] >= 0]
                    assert regions and all(region['address'] >= 1 << 32
                                           for region in regions), regions
                    high_bars_checked = True
                proc.stdin.write(prompts[stage][1])
                stage += 1
            elif log_name in ('gpu', 'compiler-build', 'makedev', 'installboot', 'futex', 'extent', 'pty', 'filesystems', 'ipc', 'kernel-native', 'kernel-config', 'perl', 'bootstrap-tools', 'world-build', 'crypto-tools', 'tls', 'crypto', 'memory', 'toolchain', 'build-tools', 'native-libraries') and stage == len(prompts) and re.search(rb'(?:^|[\r\n])# $', output):
                raise RuntimeError(f'{log_name} check returned to the shell before successful shutdown; see build/{log_prefix}-test.log')
            if log_name == 'gpu' and not gpu_captured and b'\nGPU_FRAME_READY\r\n' in output:
                from framebuffer_check import check_color_bars
                capture = root / f'build/{log_prefix}-frame.ppm'
                qmp('screendump', {'filename': str(capture)})
                check_color_bars(capture, root / f'build/{log_prefix}-frame.png')
                gpu_captured = True
                proc.stdin.write(b'\n')
            if log_name == 'balloon' and not balloon_done and b'\nBALLOON_READY\r\n' in output:
                assert qmp('query-balloon')['actual'] == 512 * 1024 * 1024
                for target_mb in (256, 384, 512):
                    target = target_mb * 1024 * 1024
                    qmp('balloon', {'value': target})
                    end = time.monotonic() + 10
                    while qmp('query-balloon')['actual'] != target:
                        assert time.monotonic() < end, f'balloon did not reach {target_mb} MiB'
                        time.sleep(0.05)
                    print(f'Balloon reached {target_mb} MiB', flush=True)
                balloon_done = True
                proc.stdin.write(b'\n')
            if log_name == 'rtc' and not rtc_done and b'\nRTC_SET\r\n' in output:
                registers = qmp('human-monitor-command',
                    {'command-line': 'xp /2wx 0x100d012c'})
                words = re.findall(r'0x([0-9a-fA-F]{8})', registers)
                assert len(words) == 2, registers
                packed, year = map(lambda x: int(x, 16), words)
                assert year == 130, registers
                assert ((packed >> 26) & 63, (packed >> 21) & 31,
                        (packed >> 16) & 31, (packed >> 10) & 63) == (3, 1, 1, 2), registers
                assert 3 <= ((packed >> 4) & 63) < 13, registers
                rtc_done = True
                proc.stdin.write(b'\n')
            if log_name == 'hid' and hid_round < 2 and (f'\nHID_READY_{hid_round + 1}\r\n'.encode() in output):
                qmp('send-key', {'keys': [{'type': 'qcode', 'data': 'a'}], 'hold-time': 100})
                qmp('input-send-event', {'events': [
                    {'type': 'rel', 'data': {'axis': 'x', 'value': 17}},
                    {'type': 'btn', 'data': {'button': 'left', 'down': True}}]})
                time.sleep(0.1)
                qmp('input-send-event', {'events': [
                    {'type': 'btn', 'data': {'button': 'left', 'down': False}}]})
                hid_round += 1
            if log_name == 'hid' and not hid_removed and b'\nHID_CLOSED\r\n' in output:
                qmp('device_del', {'id': 'kbd'})
                qmp('device_del', {'id': 'mouse'})
                hid_removed = True
            if log_name == 'hid' and hid_removed and not hid_added and all(
                    name in output for name in (b'wskbd0 detached', b'wsmouse0 detached')):
                qmp('device_add', {'driver': 'usb-kbd', 'id': 'kbd', 'bus': 'xhci.0'})
                qmp('device_add', {'driver': 'usb-mouse', 'id': 'mouse', 'bus': 'xhci.0'})
                hid_added = True
            if log_name == 'hid' and hid_added and not hid_reopened and all(
                    output.count(name) == 2 for name in (b'wskbd0 at ukbd0', b'wsmouse0 at ums0')):
                proc.stdin.write(b'\n')
                hid_reopened = True
            if b"panic:" in output:
                # Allow the complete diagnostic line to arrive.
                if b"\n" in output.split(b"panic:", 1)[1]:
                    break
        if b"panic:" not in output:
            while True:
                line = stream.readline()
                if not line:
                    break
                events.append(json.loads(line))
            assert proc.wait(timeout=5) == 0, proc.returncode
    finally:
        console_log.close()
        stream.close()
        sock.close()
        (root / f"build/{log_prefix}-qmp.json").write_text(json.dumps(events, indent=2))
        if proc.poll() is None:
            proc.terminate()
        proc.communicate(timeout=5)
        if args.save_image:
            subprocess.run(['cp', '--reflink=auto', '--sparse=always', '--',
                            str(disk), str(args.save_image)], check=True)
        if args.save_fat_image:
            shutil.copyfile(fat_disk, args.save_fat_image)
    print(output.decode(errors="replace"), end="")
    assert b'splassert:' not in output, 'kernel interrupt-priority assertion in guest log'
    if efi_boot:
        assert b'EFI_KERNEL_LOADED:' in output, output
        assert b'EFI memory handoff accepted' in output, output
        assert b'EFI_LOADER_FAILED:' not in output, output
    if args.require_efi_ffs_version:
        assert efi_boot and f"EFI_FFS_FORMAT: FFS{args.require_efi_ffs_version}".encode() in output, output
    if args.require_efi_ffs:
        assert efi_boot and b'EFI_FFS_KERNEL:' in output, output
    if args.require_efi_entropy:
        assert b'EFI_RANDOM_OK:' in output and b'random: good seed from bootblocks' in output, output
        assert b'warning: no entropy supplied' not in output, output
    if args.require_installer_md:
        assert b'INSTALLER_MD_OK:' in output, output
    if args.require_high_bars:
        assert high_bars_checked, 'High BAR assignments were not checked'
    if args.require_auto_root:
        assert b"root device:" not in output and b"root device (default" not in output, output
        assert b"swap device" not in output, output
    assert b"panic:" not in output, output
    assert ("root on "+root_disk+"a").encode() in output, output
    if args.ramdisk_root:
        if not efi_boot:
            assert b"sd0 at" not in output, output
        assert b"RAMDISK_WRITE_OK" in output, output
    if args.disk_device == "usb":
        assert (args.usb_controller + "0 at pci0").encode() in output, output
        assert b"umass0 at uhub" in output, output
        assert (f"scsibus{root_unit} at umass0").encode() in output, output
        if args.usb2 or args.usb_controller == 'ehci':
            assert re.search(rb'umass0 at uhub[^\r\n]*rev 2.00/', output), output
    if args.disk_device == "vioscsi":
        assert b"vioscsi0 at virtio0" in output, output
        assert b"scsibus0 at vioscsi0" in output, output
        if args.preceding_disk:
            assert b"sd0 at scsibus0 targ 0 lun 0" in output, output
            assert b"sd1 at scsibus0 targ 1 lun 0" in output, output
    if args.disk_device in ("ahci", "nvme"):
        assert (args.disk_device + "0 at pci0").encode() in output, output
        assert ("scsibus0 at " + args.disk_device + "0").encode() in output, output
    if args.disk_bridge:
        for marker in (b'ppb0 at pci0 dev 1 function 0', b'pci1 at ppb0 bus 1',
                       b'virtio0 at pci1 dev 0 function 0'):
            assert marker in output, output
    assert b"syncing disks... done" in output, output
    assert b"Attempting to power down..." in output, output
    if args.require_interrupt:
        controller = {'virtio': 'virtio0', 'vioscsi': 'virtio0', 'ahci': 'ahci0', 'nvme': 'nvme0', 'usb': args.usb_controller + '0'}[args.disk_device]
        token = {'intx': 'PCH irq', 'msi': 'msi,', 'msix': 'msix'}[args.require_interrupt]
        assert re.search(controller.encode() + rb'[^\r\n]*: ' + token.encode(), output), output
        if args.network_port and args.nic_device == 'virtio' and args.require_interrupt == 'msix':
            assert b'virtio1: msix per-VQ' in output, output
        if log_name == 'hid' and args.require_interrupt == 'msix':
            assert re.search(rb'xhci0 at pci0[^\r\n]*: msix,', output), output
    if log_name == "init":
        assert b"\nOpenBSD loongarch64\r\n" in output, output
    if log_name == "shell":
        assert b"OpenBSD release shell: PASS" in output, output
    if args.efi_multiuser_crypto:
        assert efi_boot and log_name == 'crypto', 'requires EFI crypto fixture'
        assert b'EFI_MULTIUSER_CRYPTO_START' in output, output
        assert b'bootargs: -s' not in output, output
        assert b'Enter pathname of shell' not in output, output
    if interactive:
        if args.efi_multiuser_crypto:
            pass
        elif log_name == 'login':
            assert b"Enter pathname of shell" not in output, output
            assert re.search(rb"(?:^|[\r\n])ACCOUNT_DATABASE_OK\r\n", output), output
            assert b"Login incorrect" in output, output
            assert b"init: kernel security level changed from 0 to 1" in output, output
            assert b"\nLOGIN_OK: release getty/login, root identity and su credentials\r\n" in output, output
        else:
            assert b"bootargs: -s" in output, output
            assert b"Enter pathname of shell or RETURN for sh:" in output, output
        if log_name == 'login':
            pass
        elif log_name == 'native-libraries':
            assert b'sd1 at scsibus1' in output, output
            if args.require_native_pthread:
                assert b'NATIVE_PTHREAD_OK:' in output, output
                assert b'NATIVE_PTHREAD_LOADED_OK:' in output, output
                assert len(re.findall(rb'(?:^|[\r\n])PTHREAD_OK:', output)) == 2, output
            elif args.require_native_csu:
                assert b'NATIVE_CSU_OK:' in output, output
                assert output.count(b'SDK_OK:') == 2, output
                assert output.count(b'SSP_OK:') == 2, output
                assert output.count(b'STATIC_PIE_OK:') == 2, output
                addresses = re.findall(rb'(?:^|[\r\n])STATIC_PIE_ADDRESS=(0x[0-9a-f]+)', output)
                assert len(addresses) == 2 and len(set(addresses)) == 2, output
            elif args.require_native_kernel:
                assert b'NATIVE_KERNEL_BUILD_OK:' in output, output
                assert ('NATIVE_KERNEL_CONFIG_OK: ' + args.native_kernel_config + ('.PROF' if args.native_kernel_profile else '')).encode() in output.replace(b'\r', b'').splitlines(), output
                assert b'NATIVE_KERNEL_BUILD_FAILED:' not in output, output
            elif args.require_native_efi:
                assert b'NATIVE_EFI_BUILD_OK:' in output and b'NATIVE_EFI_SYMBOLS_OK:' in output, output
                assert b'NATIVE_EFI_FAILED:' not in output, output
            elif args.require_native_installer:
                for marker in (b'NATIVE_INSTALLER_GENERATORS_OK:', b'NATIVE_INSTALLER_OBJECTS_OK:', b'NATIVE_INSTALLER_SHELL_OK', b'NATIVE_INSTALLER_BUILD_OK:'):
                    assert marker in output, output
                assert b'NATIVE_INSTALLER_FAILED:' not in output, output
            elif args.require_installer_support:
                for marker in (b'INSTALLER_SUPPORT_DATA_OK:', b'INSTALLER_SUPPORT_EMBED_OK:', b'INSTALLER_SUPPORT_BUILD_OK:'):
                    assert marker in output, output
                assert b'INSTALLER_SUPPORT_FAILED:' not in output, output
            elif args.require_installer_assembly:
                for marker in (b'INSTALLER_ASSEMBLY_ROOT_OK:', b'INSTALLER_ASSEMBLY_BUILD_OK:'):
                    assert marker in output, output
                assert b'INSTALLER_ASSEMBLY_FAILED:' not in output, output
            elif args.require_compiler_import:
                for marker in (b'COMPILER_IMPORT_OK:', b'MESA_TLS_OK:',
                               b'CXX_DLOPEN_OK:', b'CXX_LINKED_OK:',
                               b'CACHE_SYNC_OK:', b'COMPILER_RUNTIME_OK:',
                               b'CLANG_RESOURCE_HEADERS_OK:'):
                    assert marker in output, 'missing compiler import check: ' + repr(marker)
                assert b'COMPILER_IMPORT_FAILED:' not in output, output
            elif args.require_native_compiler:
                if args.require_compiler_runtime:
                    for marker in (b'COMPILER_RUNTIME_BUILT:', b'MESA_TLS_OK:', b'CXX_DLOPEN_OK:', b'CXX_LINKED_OK:', b'CACHE_SYNC_OK:', b'COMPILER_RUNTIME_OK:'):
                        assert marker in output, 'missing native compiler runtime check: ' + repr(marker)
                if args.require_compiler_self_rebuild:
                    for marker in (b'COMPILER_SELF_HOST_OK:', b'COMPILER_CLEAN_OK:', b'COMPILER_SELF_REBUILD_OK:'):
                        assert marker in output, output
                compiler_stages = ((b'COMPILER_RETAINED_OBJECTS_OK:', b'COMPILER_VALIDATION_OK:')
                                   if args.require_retained_compiler else
                                   (b'COMPILER_ARCHIVE_TOOLS_OK:', b'COMPILER_BUILD_OBJECTS_OK:', b'COMPILER_BUILD_OK:'))
                for marker in (*compiler_stages, b'COMPILER_PROGRAM_OK:', b'COMPILER_CXX_PROGRAM_OK:', b'COMPILER_ROUNDING_OK:'):
                    assert marker in output, output
                assert b'COMPILER_BUILD_FAILED:' not in output, output
            elif args.require_native_ldso:
                for marker in (b'\nNATIVE_LDSO_BUILD_OK\r\n', b'\nNATIVE_LDSO_REGRESS_OK\r\n'):
                    assert marker in output, 'missing native loader verification: ' + repr(marker)
                assert b'NATIVE_LDSO_FAILED:' not in output, 'native loader build/regression failure'
            elif args.require_dns_rebuild:
                for marker in (b'DNS_CONFIGURE_OK: nsd', b'DNS_CONFIGURE_OK: unbound',
                               b'DNS_INSTALL_OK: nsd', b'DNS_INSTALL_OK: unbound',
                               b'DNS_REBUILD_OK:'):
                    assert marker in output, output
                assert b'DNS_REBUILD_FAILED:' not in output, output
            elif args.require_base_regress:
                for marker in (b'BASE_REGRESS_SUITE_OK: libc', b'BASE_REGRESS_SUITE_OK: libpthread', b'BASE_REGRESS_OK:'):
                    assert marker in output, output
                assert b'BASE_REGRESS_FAILED:' not in output, output
            elif args.require_release_sets:
                for marker in (b'RELEASE_SET_CONTENTS_OK: base', b'RELEASE_SET_CONTENTS_OK: comp',
                               b'RELEASE_SET_CONTENTS_OK: game', b'RELEASE_SET_CONTENTS_OK: man',
                               b'RELEASE_SETS_OK:'):
                    assert marker in output, output
                assert b'RELEASE_SETS_FAILED:' not in output, output
            elif args.require_release_stage:
                for marker in (b'RELEASE_DISTRIBUTION_OK:', b'RELEASE_KERNEL_RELINK_OK:', b'RELEASE_STAGE_OK:'):
                    assert marker in output, output
                assert b'RELEASE_STAGE_FAILED:' not in output, output
            elif args.require_binary_tools:
                assert b'BINARY_TOOLS_OK:' in output, output
                assert b'BINARY_TOOLS_FAILED:' not in output, output
            elif args.require_native_world:
                for marker in (b'WORLD_PREREQUISITES_OK:', b'WORLD_BUILD_OK:'):
                    assert marker in output, output
                if b'WORLD_RESUME_PREPARED_OK:' in output:
                    assert b'WORLD_REUSE_CLEAN:' in output, output
                else:
                    assert b'WORLD_GENERATORS_OK:' in output and b'WORLD_OBJECTS_OK:' in output, output
                assert b'WORLD_BUILD_FAILED:' not in output, output
            elif args.require_native_perl:
                assert b'NATIVE_PERL_OK:' in output, output
                assert b'PERL_SYSCALL_GENERATOR_OK:' in output, output
                assert b'PERL_BUILD_FAILED:' not in output, output
                if args.require_perl_export:
                    assert b'PERL_EXPORT_OK:' in output, output
                    assert b'PERL_SHARED_LIBRARY_EXPORT_OK:' in output, output
            elif args.require_native_libc:
                if args.require_libc_jump:
                    for linkage in ('dynamic', 'static'):
                        for test in ('fpu', '_setjmp', 'setjmp', 'sigsetjmp'):
                            assert ('LIBC_JUMP_FPU_OK:' + linkage + ':' + test).encode() in output, output
                    assert b'LIBC_JUMP_FAILED:' not in output, output
                for marker in (b'NATIVE_LIBC_OK:', b'NATIVE_LIBC_LOADED_OK:', b'NATIVE_LIBC_STATIC_OK:'):
                    assert marker in output, output
                assert output.count(b'SDK_OK:') == 2, output
                assert output.count(b'SSP_OK:') == 2, output
            else:
                for marker in (b'NATIVE_LORDER_OK:', b'NATIVE_SHARED_LIBRARIES_OK:', b'NATIVE_STATIC_LIBRARIES_OK:', b'NATIVE_MATH_OK:', b'NATIVE_LIBRARIES_OK:'):
                    assert marker in output, output
        elif log_name == 'build-tools':
            for marker in (b'AWK_OK:', b'YACC_OK:', b'LEX_OK:', b'GENERATORS_OK:', b'BUILD_TOOLS_OK:'):
                assert marker in output, output
        elif log_name == 'kernel-native':
            assert b'NATIVE_KERNEL_BUILD_OK:' in output, output
            assert b'NATIVE_KERNEL_BUILD_FAILED:' not in output, output
        elif log_name == 'kernel-config':
            assert b'KERNEL_ARCH_TRAVERSAL_OK:' in output, output
            assert b'NATIVE_KERNEL_CONFIG_OK:' in output, output
        elif log_name == 'perl':
            assert b'NATIVE_PERL_OK:' in output, output
            assert b'PERL_SYSCALL_GENERATOR_OK:' in output, output
            assert b'PERL_BUILD_FAILED:' not in output, output
        elif log_name == 'bootstrap-tools':
            assert b'BUILD_LOOKUPS_OK:' in output, output
            assert b'CONFIGURE_TOOLS_OK:' in output, output
            assert b'RPC_GENERATOR_OK:' in output, output
            assert b'MANDOC_OK:' in output, output
            assert b'BOOTSTRAP_TOOLS_OK:' in output, output
        elif log_name == 'world-build':
            assert b'WORLD_PREREQUISITES_OK:' in output, output
            assert b'WORLD_GENERATORS_OK:' in output, output
            assert b'WORLD_OBJECTS_OK:' in output, output
            assert b'WORLD_BUILD_OK:' in output, output
            assert b'WORLD_BUILD_FAILED:' not in output, output
        elif log_name == 'crypto-tools':
            for marker in (b'OPENSSL_TOOL_OK:', b'NETCAT_TOOL_OK:', b'NETCAT_TLS_OK:', b'CRYPTO_TOOLS_OK:'):
                assert marker in output, output
        elif log_name == 'tls':
            assert b'TLS_STATIC_OK:' in output, output
            assert b'TLS_SHARED_OK:' in output, output
        elif log_name == 'gpu':
            assert gpu_captured, 'GPU framebuffer was not captured'
            assert b'wsdisplay0 at viogpu0' in output, output
            assert b'GPU_OK: wsdisplay identity, geometry, mmap and host-verified pixels' in output, output
        elif log_name == 'crypto':
            assert b'CRYPTO_STATIC_OK:' in output, output
            assert b'CRYPTO_SHARED_OK:' in output, output
        elif log_name == 'filesystems':
            assert b'FILESYSTEMS_OK:' in output, output
            assert b'FILESYSTEMS_FAILED:' not in output, output
        elif log_name == 'newfs':
            if args.image.stem == 'gpt-newfs-test':
                assert b'GPT_OK:' in output, output
                assert b'ESP_OK:' in output, output
                for fat_type in (12, 16, 32):
                    assert f'FAT{fat_type}_OK:'.encode() in output, output
            assert b'NEWFS_FFS1_OK:' in output, output
            assert b'NEWFS_FFS2_OK:' in output, output
            assert b'MFS_OK:' in output, output
            assert b'NEWFS_FAILED:' not in output, output
        elif log_name == 'vnd':
            assert b'VND_OK:' in output, output
            assert b'VND_FAILED:' not in output, output
        elif log_name == 'tcpdump':
            assert b'TCPDUMP_OK:' in output, output
            assert b'TCPDUMP_FAILED:' not in output, output
        elif log_name == 'bpf':
            assert b'BPF_OK:' in output, output
        elif log_name == 'pty':
            assert b'PTY_IO_OK:' in output, output
            assert b'PTY_SHELL_OK:' in output, output
        elif log_name == 'compiler-build':
            for marker in (b'COMPILER_ARCHIVE_TOOLS_OK:', b'COMPILER_BUILD_OBJECTS_OK:', b'COMPILER_PROGRAM_OK:', b'COMPILER_CXX_PROGRAM_OK:', b'COMPILER_BUILD_OK:'):
                assert marker in output, output
            assert b'COMPILER_BUILD_FAILED:' not in output, output
        elif log_name == 'makedev':
            assert b'MAKEDEV_OK:' in output, output
            assert b'MAKEDEV_FAILED:' not in output, output
        elif log_name == 'installboot':
            assert b'INSTALLBOOT_OK:' in output and b'INSTALLBOOT_ERROR_OK:' in output, output
            assert b'INSTALLBOOT_FAILED:' not in output, output
        elif log_name == 'extent':
            normalized = output.replace(b'\r', b'')
            actual = normalized.split(b'EXTENT_RELEASE_BEGIN\n', 1)[1].split(
                b'EXTENT_RELEASE_END\n', 1)[0]
            expected = b'\n'.join((root / 'upstream/openbsd-8.0/regress/sys/kern/extent/extest.exp').read_bytes().splitlines()[4:]) + b'\n'
            assert actual == expected, (actual, expected)
            assert b'EXTENT_BOUNDARY_OK:' in output, output
            assert b'EXTENT_NEGATIVE_CONTROL_OK' in output, output
            assert b'EXTENT_REGRESS_FAILED:' not in output, output
        elif log_name == 'futex':
            assert b'FUTEX_REGRESS_OK:' in output, output
            assert b'FUTEX_REGRESS_FAILED:' not in output, output
        elif log_name == 'ipc':
            assert b'SYSV_IPC_OK:' in output, output
            assert b'FIFO_OK:' in output, output
        elif log_name == 'smp':
            assert f'SMP_USER_OK: {args.cpus} CPUs, {args.cpus * 2} workers, COW, mappings and FP'.encode() in output, output
            for cpu in range(args.cpus):
                assert f'SMP_CPU_WORK: cpu {cpu} user ticks '.encode() in output, output
        elif log_name == 'memory':
            assert b'MEMORY_OK: 8 GiB guest, 5 GiB page contents and fork isolation' in output, output
        elif log_name == 'vector':
            assert b'VECTOR_OK:' in output, output
        elif log_name == 'toolchain':
            for marker in (b'NATIVE_C_OK:', b'STATIC_PIE_OK:', b'NATIVE_CXX_OK:', b'NATIVE_SHARED_CXX_OK:', b'CXX_SHARED_OK:', b'NATIVE_ARCHIVE_OK:', b'NATIVE_DYNAMIC_OK:', b'NATIVE_PIE_LIBRARIES_OK:', b'DYNAMIC_OK:', b'RELRO_OK:', b'NATIVE_BASE_BUILD_OK:', b'NATIVE_ELF_OK: static PIE /tmp/base-install/bin/echo', b'NATIVE_ELF_OK: static PIE /tmp/base-install/bin/pwd', b'NATIVE_ELF_OK: dynamic PIE /tmp/base-install/usr/bin/uname', b'SSP_OK:', b'SDK_OK:', b'CXX_THREADS_OK:', b'CXX_OK:', b'TOOLCHAIN_OK:'):
                assert marker in output, output
            addresses = re.findall(rb'(?:^|[\r\n])PIE_ADDRESS=(0x[0-9a-f]+)', output)
            assert len(addresses) == 2 and addresses[0] != addresses[1], addresses
            static_addresses = re.findall(rb'STATIC_PIE_ADDRESS=(0x[0-9a-f]+)', output)
            assert len(static_addresses) == 2 and static_addresses[0] != static_addresses[1], static_addresses
        elif log_name == 'tablegen':
            assert b'TABLEGEN_FULL_OK: all ten native LoongArch backend generators' in output, output
            assert b'TABLEGEN_OK: native LLVM generation, deterministic output and invalid-input rejection' in output, output
        elif log_name in ('cxx', 'cxx-shared'):
            assert b'CXX_THREADS_OK: concurrent exceptions and thread-local destructors' in output, output
            if log_name == 'cxx-shared':
                assert b'CXX_SHARED_OK:' in output, output
            assert b'CXX_OK: containers, RTTI, exceptions and unwinding destructors' in output, output
        elif log_name == 'sdk':
            assert b'SSP_OK: randomized exec guard and fatal stack-overflow detection' in output, output
            assert b'SDK_OK: Clang driver link, libc/libm, binary128, constructors and native TLS' in output, output
        elif log_name == 'native-make':
            assert b'INSTALL_OK: native make install, ownership, modes, timestamps and backups' in output, output
            assert b'NATIVE_MAKE_OK: parallel recipes, dependencies, recursion and failure handling' in output, output
        elif log_name == 'archive':
            assert b'COMPRESSION_OK: gzip/LZW, CRC rejection, concatenation and compressed tar' in output, output
            assert b'ARCHIVE_OK: pax formats, tar/cpio interfaces, links and streaming' in output, output.decode(errors='replace')
        elif log_name == 'kvm':
            assert b'\nKVM_OK: live process/argv, dump page walk, direct map and invalid-input rejection\r\n' in output, output
            assert b'\nKVM_UTILS_OK: release dmesg, ps, fstat and vmstat\r\n' in output, output
        elif log_name == 'utils':
            assert b'BUILD_SUPPORT_OK:' in output, output
            assert b'\nUTILS_OK: release inspection, pipelines, traversal and file mutation\r\n' in output, output
        elif log_name == 'hid':
            assert hid_round == 2 and hid_removed and hid_added and hid_reopened
            assert b'\nHID_HOTPLUG_OK: keyboard and mouse reattached and usable\r\n' in output, output
            for device in ('kbd', 'mouse'):
                assert any(e.get('event') == 'DEVICE_DELETED' and
                    e.get('data', {}).get('device') == device for e in events), events
            assert b'wskbd0 at ukbd0' in output, output
            assert b'wsmouse0 at ums0' in output, output
            assert b'\nHID_OK: USB key press/release, mouse motion and button press/release\r\n' in output, output
        elif log_name == 'rtc':
            assert rtc_done
            assert b'lsrtc0 at mainbus0: LS7A time-of-year clock' in output, output
            assert b'\nRTC_OK: leap-day boot time and clock update\r\n' in output, output
            assert b'bad clock chip time' not in output, output
            assert b"can't update clock chip time" not in output, output
        elif log_name == 'balloon':
            assert balloon_done
            assert b'viomb0 at virtio' in output, output
            assert b'\nBALLOON_OK: live memory intact and returned pages usable\r\n' in output, output
        elif args.entropy:
            attached = re.findall(rb'viornd(\d+) at virtio', output)
            assert len(set(attached)) == args.entropy_devices, output
            entropy_trace = trace.read_text()
            # Only successful guest completion rearms each driver's timer.
            for event, suffix in (('pushed', 'pushed'), ('request', 'requested')):
                counts = Counter(re.findall(r'virtio_rng_' + event +
                    r' rng (0x[0-9a-f]+): 16 bytes ' + suffix, entropy_trace))
                assert len(counts) == args.entropy_devices and min(counts.values()) >= 2, counts
            if args.entropy_devices == 20:
                # The QEMU trace reports the vector minus the 32-vector PIC range.
                vectors = [int(n) + 32 for n in re.findall(
                    r'loongarch_msi_set_irq set msi irq (\d+)', entropy_trace)]
                assert any(v >= 64 for v in vectors), vectors
                assert output.count(b'msix per-VQ') == args.entropy_devices + 1, output
            assert b'\nENTROPY_WAIT_OK\r\n' in output, output
        elif args.network_port:
            assert b'NETWORK_FAILED:' not in output, output
            marker = b"NETWORK6_OK:" if args.network_ipv6 else b"NETWORK_OK:"
            assert b"\n" + marker + b" TCP 262144 bytes each direction verified\r\n" in output, output
            assert (b"vio0 at virtio" if args.nic_device == "virtio" else network_interface.encode() + b" at pci0") in output, output
            if args.nic_device in ("e1000", "rtl8139"):
                assert re.search(network_interface.encode() + rb" at pci0[^\r\n]*PCH irq", output), output
            elif args.nic_device == "e1000e":
                assert re.search(rb"em0 at pci0[^\r\n]*: msi,", output), output
            assert b"3 packets transmitted, 3 packets received, 0.0% packet loss" in output, output
            if args.network_dhcp:
                interface = network_interface.encode()
                assert b'DHCPACK on ' + interface in output, output
                assert b'DHCP_RESOLVER_OK: resolvd installed the DHCP nameserver' in output, output
                assert b'Requesting -> Bound' in output, output
                assert b'DHCP_OK: address and default route assigned by release dhcpleased' in output, output
                assert re.search(rb'gateway: 10\.0\.2\.2', output), output
            else:
                assert b"add net default: gateway 10.0.2.2" in output, output
            if args.network_ipv6:
                assert output.count(b"3 packets transmitted, 3 packets received, 0.0% packet loss") == 2, output
        elif log_name in ('dynamic', 'pie'):
            assert b'\nDYNAMIC_OK: release ld.so, shared symbol, PLT, constructor and TLS\r\n' in output, output
            assert b'\nDYNAMIC_UTILITIES_OK\r\n' in output, output
            assert b'\nRELRO_OK: executable, libc and DSO reject writes\r\n' in output, output
            if log_name == 'pie':
                addresses = re.findall(rb'(?:^|[\r\n])PIE_ADDRESS=(0x[0-9a-f]+)', output)
                assert len(addresses) == 2 and addresses[0] != addresses[1], output
        elif log_name == 'pthread':
            assert b'\nPTHREAD_OK: create/join, mutex/cond, TLS, errno, FP, destructors, cancellation and fork\r\n' in output, output
        elif log_name == 'math':
            assert b'\nMATH_OK: libm, binary128, rounding, flags and five SIGFPE traps\r\n' in output, output
        elif not args.storage_phase:
            assert b"\nRELEASE_INIT_OK\r\n" in output, output
            if args.require_crunchgen:
                assert b"\nCRUNCHGEN_DISPATCH_OK\r\n" in output, output
        else:
            marker = 'STORAGE_' + args.storage_phase.upper() + '_OK'
            assert ('\n' + marker + '\r\n').encode() in output, output
        assert b"/etc/rc: No such file" not in output, output
    if args.require_root_fsck or args.storage_phase in ('audit', 'read') or log_name in ('vnd', 'newfs'):
        for diagnostic in (b" BAD", b" WRONG", b" MISSING", b"SALVAGE?",
                           b"UNEXPECTED INCONSISTENCY", b"CORRECT?", b"FIX?"):
            assert diagnostic not in output, output
        assert b"Phase 5 - Check Cyl groups" in output, output
    if args.require_secondary_hatch:
        assert args.cpus > 1, 'secondary hatch requires multiple exposed CPUs'
        for cpu in range(1, args.cpus):
            assert f"CPU {cpu}: local timer checked, 4 interrupts at IPL_CLOCK".encode() in output, output
            assert f"CPU {cpu}: kernel entry, TLB IPI ready, scheduler parked".encode() in output, output
    assert any(e.get("event") == "SHUTDOWN" and
               e.get("data", {}).get("guest") is True and
               e["data"].get("reason") == "guest-shutdown" for e in events), events
print(f"PASS: {log_prefix} fixture: native ELF on FFS root, synced poweroff")
