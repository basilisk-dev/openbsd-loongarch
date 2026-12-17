# Repeating QEMU release acceptance

The download includes a normal installer and all eight sets. A contributor can
repeat installation and runtime checks from a source checkout and those binary
assets; the maintainer's compiler-build VM is not required for these tests.
Building every artifact from a fresh checkout remains a separate, unfinished
reproducibility task described in the [roadmap](roadmap.md).

Use a LoongArch Linux host with KVM, Python 3.11+, QEMU and the EDK2 paths shown
in the [installation guide](qemu-release.md). Run from the repository root.
The harnesses expect the `build/` directory to exist. Use `sg kvm -c '…'` around
the Python commands if your login session has not picked up KVM group access.
These tests use disposable disks and a fixed test-only guest password; do not
point them at a personal installed system.

## Install and boot

Verify and decompress the downloaded installer as described in the installation
guide. Extract the release-tree archive into a new directory, for example:

```sh
mkdir -p build/qemu-download
tar -xzf /path/to/openbsd80-loongarch64-release-tree.tar.gz -C build/qemu-download
python3 tools/check-release-install.py \
  --release build/qemu-download \
  --media /path/to/install80-loongarch64-qemu.img \
  --usb-sets --with-xenocara --kernel-irqchip off \
  --disk build/qemu-check-installed.img --log-prefix qemu-check-install
```

The target disk must not already exist. This boots the normal installer,
partitions an 8 GiB virtual target, installs every base/X set and the available
recovery kernel, and requires successful kernel relinking and clean shutdown.
It uses an unattended response file through the normal installer; it does not
replace installation with manual file extraction.

Boot the installed disk without installer media:

```sh
python3 tools/check-installed-release.py \
  --disk build/qemu-check-installed.img --cpus 4 --memory-mib 8192 \
  --kernel-irqchip off --usb-input --require-ksyms \
  --require-pf-traffic --require-nfs --timeout 1800 \
  --log-prefix qemu-check-runtime
```

This checks EFI boot, multiuser login, native C compilation, network transfers,
PF/CARP, NFS, kernel symbols and real QMP-injected USB events. It waits for the
normal background kernel relink before shutting down. Logs are written under
`build/` using the selected prefix.

For HTTP installation, omit `--usb-sets`, use the downloaded `miniroot80.img`,
and choose another new disk/log prefix. The harness serves the supplied release
tree on a temporary local HTTP server. To test a same-version upgrade, add
`--upgrade-from build/qemu-check-installed.img` to the installer command and
choose a new `--disk` destination, then boot that upgraded disk separately.

## Graphics

The host Python environment also needs Pillow for screen-capture verification.

Build the Xorg test payload and check framebuffer output, software GLX and
keyboard/pointer events:

```sh
python3 tools/build-xorg-frame-check.py --input --auto-config --output build/qemu-xorg-check
python3 tools/check-installed-release.py \
  --disk build/qemu-check-installed.img --cpus 4 --memory-mib 8192 \
  --kernel-irqchip off --usb-input --graphical-console --x11-input \
  --gpu-frame build/qemu-framebuffer.png --x11-frame build/qemu-xorg.png \
  --check-files build/qemu-xorg-check \
  --check-script build/qemu-xorg-check/check.sh \
  --timeout 1800 --log-prefix qemu-check-xorg
```

Each payload/frame output must be new. The test checks guest-rendered pixels
against a QEMU screen capture; a successful Xorg process alone is insufficient.

The normal graphical-login check uses automatic Xorg configuration and requires
an actual `xlogin` window with normal X authorization:

```sh
python3 tools/check-installed-release.py \
  --disk build/qemu-check-installed.img --cpus 4 --memory-mib 8192 \
  --kernel-irqchip off --usb-input --graphical-console --xenodm-login \
  --gpu-frame build/qemu-greeter-framebuffer.png \
  --check-script bootstrap/user/installed-xenodm-check.sh \
  --timeout 600 --log-prefix qemu-check-xenodm
```

`--graphical-console` enables a private VNC display for the test while retaining
serial I/O, so graphical firmware is exercised without a visible host window.
The xenodm fixture writes its status directly to QEMU's `/dev/tty00`: normal
`xconsole` startup redirects `/dev/console` into its GUI window.
With `--xenodm-login`, the check creates a disposable user, types its credentials
through the virtual USB keyboard and requires the default fvwm/xterm session.
The account is removed afterward. Omit that flag for a greeter-only check.
The separate `--auto-config` Xorg check above exercises actual keyboard and
pointer events through the default configuration, including raw keyboard mode.

## Evidence and limits

The release's `provenance.json` records the exact artifacts, firmware hashes,
profiles and validation-log hashes. `validation-logs.tar.gz` includes the actual
commands, console logs and generated check payloads for the release run,
including SMP, audio and compiler-runtime checks.

Checksums and archive-member checks establish which files were tested. They do
not replace runtime tests. QEMU success does not establish physical hardware
support, and the [physical reports](physical-acpi-test.md) remain separate.
The native refresh retained unchanged, previously qualified world/compiler
and installer-utility inputs, and reused the four unchanged Xenocara sets.
The native EFI loader was rebuilt to prefer the selected installation medium
before searching other disks. This was not a new clean full compiler/world/X
build. The provenance distinguishes tests repeated on the final media from
additional checks of its unchanged kernel, userland and X sets.
