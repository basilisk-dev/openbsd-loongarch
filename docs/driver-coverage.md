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
`DRIVERS`. All 1460 objects compiled; the complete LoongArch kernel linked with
only the eight expected linker-script boundaries unresolved in the intermediate
relocatable object. This is still a cross-built validation kernel, not the
native release kernel. Radeon/AMDGPU hardware functionality is untested.

The native and cross-build make templates carry the DRM include paths from
upstream arm64. DRM's Linux compatibility atomic header supplies LoongArch
read/write/full barriers using `membar_sync()` (`dbar 0` with a compiler memory
clobber); existing upstream fallbacks supply SMP/DMA barriers. No ordering
barrier is replaced by a no-op.

The machine FDT header supplies the upstream attachment structure without
re-including the unguarded flat-tree parser header. Shared FDT services and the
new interrupt dispatcher are selected for the DRM candidate. AMDGPU activation
reads ACPI S4 state only on architectures advertising ACPI; ordinary
suspend/resume remains selected otherwise. Suspend/resume is not hardware-tested.

The FDT interrupt dispatcher adapts the upstream RISC-V controller-owned handle
model. Controllers register before consumers; missing controllers and malformed
interrupt lists fail establishment. Teardown invokes the originating controller
with its private handle, then frees the wrapper. Registration is a boot-time
operation, and registered controllers must outlive their handles. No FDT
interrupt controller backend has been connected to QEMU's existing mainbus
interrupt routing yet; that routing remains unchanged. This provides real
registration/dispatch/teardown machinery, not physical GPIO qualification.

Validation:

* `python3 tools/check-fdt-intr.py` compiles the actual dispatcher with mock
  firmware/controllers and checks inherited/explicit parents, extended lists,
  empty entries, missing controllers, malformed/truncated properties, failed
  establishment, private-cookie delegation, and allocation/teardown balance.
* `build/drivers.gpu-kernel-objects.log`: successful full cross-compilation.
* `drivers-gpu-network-e1000e`: four-CPU KVM boot, MSI, three pings and 262144 TCP
  bytes each direction, verified by guest and host, synced shutdown; exit zero.
* `drivers-gpu-framebuffer`: four-CPU KVM, VirtIO display identity/geometry/mmap
  and host-verified 1280x800 pixels, synced shutdown; exit zero. This exercises
  `viogpu`, not the compiled AMD drivers.

Validated cross-kernel SHA256: `8fa5b8a8a32642b6456d69a513097e0d750861a2d3da0fcab2702c6a673a7c00`.

Other graphics drivers, non-PCI network attachments, native builds and broader
regressions remain pending. No complete exclusion inventory is claimed yet.
