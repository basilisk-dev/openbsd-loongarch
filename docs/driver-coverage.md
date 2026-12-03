# LoongArch driver coverage

The expansion is in progress. `DRIVERS` includes `GENERIC.MP` and adds 217
attachments selected from the pristine OpenBSD 8.0 riscv64 USB/PCI configuration
and amd64 PCI networking/MII configuration. An attachment is not necessarily a
unique driver. This is a validation kernel, not yet the release default.

`driver-coverage.csv` records each configured attachment separately. Build means
cross-compilation and a complete LoongArch ELF link, not physical operation.
Virtual-hardware results apply only to the named emulation and test. No physical
hardware is validated. Firmware-dependent drivers have not yet been exercised
with their firmware or hardware.

## Evidence

* `python3 tools/configure-kernel.py --config DRIVERS` succeeded.
* `python3 tools/build-kernel-objects.py --config DRIVERS` compiled 720 objects.
  `build/drivers-kernel-objects.log` contains the compiler output. The eight
  undefined symbols in the relocatable aggregate are linker-script boundaries;
  the final link with `kern.ldscript` succeeded.
* Four-CPU KVM, `kernel-irqchip=off`, booted the expanded kernel and verified
  three pings and 262144 TCP bytes in each direction with host verification:
  `drivers-network-e1000e-checked`, `drivers-network-rtl8139`, and
  `drivers-network-virtio`. All three harnesses returned zero after synced
  shutdown. QEMU's rtl8139 model attached to `re`, not `rl`.
* The first 602-object batch also passed static/shared crypto checks in
  `drivers-crypto`; that result is not a crypto retest of the 720-object kernel.
* An initial e1000e invocation incorrectly requested storage MSI while its root
  disk used MSI-X. Its traffic passed but its harness failed. The corrected
  invocation above uses the network harness's existing e1000e MSI assertion.

## Architecture fixes

No existing device driver source was changed for these batches.

* `hme`: imported its existing machine-independent core/PCI configuration
  declarations from amd64; otherwise config(8) did not know the attachment.
* `myx`: raw bus-space region access now accepts arbitrary object buffers with
  byte-pointer iteration internally, retaining the existing transfer semantics.
  This fixes the architecture interface instead of adding casts to the driver.
* `qwx`, `qwz`: exposed MSI-vector mapping and upstream arm64 capability
  negotiation. The host bridge does not advertise `PCI_FLAGS_MSIVEC_ENABLED`:
  contiguous multi-message MSI allocation is not implemented. The drivers take
  their existing single-MSI fallback. This does not claim Qualcomm runtime
  validation or multi-message MSI support. MSI-X remains a separate facility.

## Remaining audit and exclusions

No driver has been removed from these candidate batches because it failed to
compile. Remaining candidates are pending investigation, not silently excluded.
The audit must cover the other upstream bus attachments, PCI storage and other
peripherals, all Ethernet and Wi-Fi drivers, and platform-independent graphics
(including DRM). Record every final exclusion here by driver and attachment,
with the unavailable platform dependency or inherent incompatibility and source
location. Absence from the current candidate is not a completed exclusion audit.

Before promoting the expanded configuration to GENERIC: complete native build,
storage/USB/audio/display regressions and installed-system boot checks. Then
rebuild release kernels, relink archives and media consistently. A cross-linked
kernel lacks native post-link symbol processing (`/dev/ksyms` warns at boot), so
it is not a replacement for the native release kernel.

## DRM integration candidate

`DRIVERS.GPU` adds the upstream PCI `radeondrm` and `amdgpu` attachments to
`DRIVERS`. It is not a successful kernel build yet. The native and cross-build
make templates now carry the DRM include paths from upstream arm64. The DRM
Linux compatibility atomic header adds LoongArch read/write/full barriers using
`membar_sync()` (the port's `dbar 0` with a compiler memory clobber); its existing
fallbacks supply SMP/DMA barriers. No ordering barrier is replaced by a no-op.
The updated `drm_drv.o` compiled after these integration fixes.

A full build is being retried in `build/drivers.gpu-kernel-objects.log`.
Earlier diagnostics also exposed incomplete FDT platform attachment support in
`drm_linux.c` and unconditional ACPI S4 references in `amdgpu_drv.c`. These are
pending investigation, not reasons to remove the PCI GPU drivers. Other graphics
drivers and the full set of non-PCI network attachments still require audit.

The next integration pass compiled `drm_linux.o` and `amdgpu_drv.o` successfully.
The machine FDT header now supplies the upstream attachment structure without
re-including the unguarded flat-tree parser header. Shared FDT clock/GPIO/power
services are selected for the DRM candidate. AMDGPU activation now reads ACPI S4
state only on architectures advertising ACPI; ordinary suspend/resume remains
selected otherwise. This is a necessary portability change in the driver, not a
claim of tested suspend/resume.

The complete build still fails in `ofw_gpio.c`: its interrupt teardown needs
`fdt_intr_disestablish`, which is not implemented by this port. Resolve the
interrupt-cookie ownership and teardown contract before claiming a linked DRM
kernel. Do not substitute a no-op or cast arbitrary cookies to an existing
controller-specific type. The shared FDT service additions are conditional on
DRM so this unfinished integration does not break the existing release config.
