# LoongArch driver coverage

The latest [QEMU preview](qemu-release.md) has separate artifact provenance and
acceptance logs. The broader device-suite history below retains its original
test dates and scope.

Driver qualification record (2026-12-07): expanded GENERIC.MP is included in
`build/release/8.0/loongarch64/`. The final 31-case device suite passed, including
six Ethernet cases and 24 storage attachment/write/reboot/read cases. Installed
Xorg/software GLX, USB input, ten audio cycles, balloon, RTC and repeated RNG
completion also passed. See [release evidence and limitations](release-8.0.md).
Physical driver operation is not qualified by this matrix. The only reported
physical boot to userspace is on the Loongson XB612B0_V1.2 (12-core 3B6000),
where USB input remains broken. The EA EXCELSIOR NL38-N11 and ASUS XC-LS3A6M
both showed black screens; see [physical reports](physical-acpi-test.md).
Compilation evidence in the CSV does not
imply virtual or physical operation of every configured driver. The history
below retains earlier pending-build and investigation statements, superseded
by the current release results.

**Current scope:** `ste`, `wb`, `tl`, `nge`, and `lge` are excluded at the
user’s request: these legacy PCI NICs are unlikely in the intended deployments.
This is a deployment choice, not inherent LoongArch incompatibility. Their
candidate entries and the `ste` adaptations/tests have been removed. Earlier
DMA failures and `ste` conversion results below are historical, not outstanding
requirements. The network inventory now has 134 configured attachments and
55 reviewed exclusions.

Intel graphics is excluded at the user's explicit request.
`inteldrm` is no longer selected, and Intel-specific source overlays and include
paths have been removed. Earlier Intel findings below are historical, not
outstanding release requirements. Uncommitted Intel atomic-copy support was
dropped, including its CPU/trap changes. AMD graphics and portable framebuffers
remain in scope. The shared overflow-macro correction remains applicable to the
DRM compatibility layer. The regenerated DRIVERS.GPU object list was checked to
exclude `i915_driver.o`/`intel_ggtt_gmch.o` while retaining AMD and CFXGA objects.
The overlay generator now reverses known port-source symlinks when an adaptation
is removed, without overwriting unrelated files or changing upstream sources.

The expansion is in progress. The first tested `DRIVERS` configuration includes `GENERIC.MP` and adds 217
attachments selected from the pristine OpenBSD 8.0 riscv64 USB/PCI configuration
and amd64 PCI networking/MII configuration. An attachment is not necessarily a
unique driver. These earlier candidate results underpin the source promotion
described below; rebuilt release artifacts remain pending.

`driver-coverage.csv` records each configured attachment separately. Build records describe compilation/link evidence from the named candidate
checks, not physical operation or completion of every subsequent release build.
Virtual-hardware results apply only to the named emulation and test. No physical
hardware is validated. Firmware-dependent drivers have not yet been exercised
with their firmware or hardware.

## Release configuration integration

The tested expanded attachment list now belongs to `GENERIC`, inherited by
`GENERIC.MP`. `DRIVERS` and `DRIVERS.GPU` remain compatibility configuration
names selecting the same multiprocessor release configuration. Intel graphics
and the five explicitly excluded legacy PCI NICs remain absent.

Host config(8) generated both release configurations successfully. Their object
order and device configuration match the previously tested `DRIVERS.GPU` output
exactly, apart from the source-path comment in `ioconf.c`. This checks attachment
selection, not equivalence of UP and SMP machine code. The host configuration,
object-build and version tools now accept both release configuration names.
The network inventory still has 134 configured attachments, 55 reviewed
exclusions and no unexplained missing PCI/USB network attachments.

`generic-mp-expanded-native` completed the native release-named kernel and
matching relink archive. Installed EFI boot, SMP, relinking, network, storage
and graphics tests passed as detailed below. HD Audio playback passed after the
polled-response correction documented below, but repeated playback exposed
waveform gaps/truncation that remain under investigation. Final release-media validation remains pending;
existing release artifacts still contain the older smaller configuration. The coverage CSV's configuration
column describes the current source selection; hardware evidence remains tied
to the named earlier tests. The UP host cross-build `generic-expanded-cross-validation` compiled and
verified 1,524 objects, followed by a successful final executable link. The
kernel `build/bsd.generic-expanded-cross` has SHA256
`d34a6464eabeee97492913ff0b563343b2a2045ea01c8356ccce3f18c2ba9861`.
Its single-CPU KVM boot passed static/shared SHA256, big-integer, AES-GCM and
Ed25519 checks and synced poweroff (`generic-expanded-up-crypto`). The UP
VirtIO network check also passed three pings and host-verified 262144-byte
TCP transfers in each direction (`generic-expanded-up-network`). These are cross-built UP results; they
do not replace the pending native release-kernel/media checks.

## Current expanded candidate

After the requested legacy-NIC exclusions, `DRIVERS.GPU` successfully compiled
and verified 1,524 LoongArch ELF objects, including the remaining network,
CardBus/PCMCIA, SDIO, Radeon/AMDGPU and portable framebuffer candidates.
`build/drivers-scoped-compile.log` records success; the detailed compiler log is
`build/drivers.gpu-kernel-objects.log`. The eight unresolved symbols in the
relocatable aggregate were linker-script boundaries. Final linking with
`kern.ldscript` succeeded. SHA256 of the tested kernel, preserved locally as
`build/bsd.drivers-scoped-tested`:
`6e8b4e289866484522a5b9e1ed3b0cb6d8bca9f6faa9518600a1fafb38ff4c48`.

Four-CPU KVM with `kernel-irqchip=off` passed e1000e, RTL8139 and VirtIO network tests
(`drivers-scoped-network`, `drivers-scoped-rtl8139`, and `drivers-scoped-virtio`): three pings and 262144
TCP bytes in each direction with host verification, followed by synced poweroff.
The RTL8139 emulation attaches as `re`. The `drivers-scoped-framebuffer` test
passed VirtIO display identity, geometry, mmap and host-verified pixels.

The same kernel passed four-CPU KVM storage write/reboot/read tests with NVMe,
AHCI, VirtIO SCSI and USB storage through xHCI. Logs are
`drivers-scoped-{nvme,ahci,vioscsi,usb}-{write,read}`. The fixture checks FFS,
file contents, hard/symbolic links, rename, permissions, truncation/removal,
and persistence across synced poweroff and a new boot; the read phase runs
`fsck_ffs -fn`. These bounded tests do not establish sustained-load reliability.

These tests establish operation of those emulated devices, not physical AMD,
Wi-Fi, CardBus or SDIO hardware. Newly linked attachments are marked separately
from virtual-device evidence in the CSV. No physical hardware is validated.
This cross-built candidate still needs native kernel/relink construction and
integration into the consistent rebuilt release; it is not the release kernel.
Earlier compile blockers and pending-link statements below describe historical
stages and are superseded by this result for the current configured candidates.

The network-only `DRIVERS` configuration also compiled and linked successfully
with 774 objects (`build/drivers-scoped-network-only-compile.log`), demonstrating
that its CardBus/SDIO dependencies do not rely on the graphics configuration.
Four-CPU KVM e1000e ping/TCP and synced shutdown passed in
`drivers-network-only-e1000e`. Tested kernel SHA256:
`608a375a80515e56700a1aef7caa4f898560a120ef9a61b497ec9f29fdb0b114`.

Additional four-CPU KVM tests passed USB storage write/reboot/read and fsck
through EHCI and OHCI (`drivers-scoped-{ehci,ohci}-{write,read}`), and xHCI
keyboard/mouse input plus detach/reattach (`drivers-scoped-hid`).

**Historical UHCI issue (fix validated below):** `drivers-scoped-uhci-{write,read}` completed persistence
checks but emitted `splassert` diagnostics from UVM mapping at elevated IPL.
This is not a clean driver pass despite the fixture's success marker. UHCI
allocates transfer descriptors at `splusb()`; the LoongArch DMA-memory mapping
path currently allocates virtual address space through `km_alloc`. Investigate
that path, including bounce-map allocation, and repeat low/high-memory and SMP
tests after fixing it. Do not suppress the assertions or change shared UHCI
semantics merely to silence the diagnostics.

## DMA mapping correction

The LoongArch DMA implementation now uses its permanent cached RAM aliases for
coherent single-segment memory and each bounce page. This avoids kernel-map
allocation at UHCI's raised interrupt priority; bounce-page destruction frees
physical pages without removing permanent aliases. Noncontiguous and explicitly
uncached DMA memory retains the existing mapped path. Shared UHCI code and
interrupt-priority assertions are unchanged. The guest harness now rejects
`splassert` diagnostics instead of accepting functional success alone.

The 774-object `DRIVERS` kernel compiled/linked and passed four-CPU KVM UHCI
write/reboot/read plus fsck at both 512 MiB and 8192 MiB RAM with no assertions
(`dma-alias-uhci-{512,8192}-{write,read}`). High-memory e1000e ping and verified
bidirectional TCP also passed (`dma-alias-e1000e-highmem`). High-memory operation
does not by itself prove a particular transfer used a bounce page. Physical
hardware and forced-bounce fault injection remain unvalidated.

The full 1,524-object `DRIVERS.GPU` candidate also compiled/linked with this
correction and passed the four-CPU KVM VirtIO framebuffer geometry, mapping and
host-pixel check (`dma-alias-framebuffer`). Kernel SHA256:
`5cd2f9e8220f775dab9152b0ad277a3c7ff697884419855ad53585cd35c5cd70`.
A local copy is retained as `build/bsd.drivers-dma-alias-tested`.

`python3 tools/check-dma-allocation.py` executes the actual allocation, destroy,
memory-map and unmap functions with mock VM services. Fault injection covers
map allocation, physical-page allocation and fallback virtual-map failure;
noncontiguous bounce pages must all be zeroed and freed exactly once. It also
checks direct-alias ownership and multi-segment/uncached fallback cleanup.
This is software lifetime validation, not device DMA or cache-coherence proof.

The native `drivers-gpu-native` build was started before this correction. Its
output must receive the correction and be rebuilt before native release use.
A separate `build/drivers-gpu-dma-alias-updates.img` is prepared for that step;
its embedded `bus_dma.c` was extracted and compared byte-for-byte with the
current overlay. Use `tools/build-kernel-updates.py --config DRIVERS.GPU
--output <new-image>` to prepare updates without overwriting mounted media.

The DMA-corrected expanded kernel also passed four-CPU/eight-worker COW,
mapping/protection and floating-point stress, with user work on each CPU
(`drivers-dma-alias-smp`). EFI GPT/FFS boot passed entropy and symbol handoff,
automatic root selection, five-phase fsck and static/shared crypto through
`/etc/rc`, followed by synced poweroff (`drivers-dma-alias-efi-multiuser`).
The compact GPT fixture uses a debug-stripped kernel; comparison verified every
PT_LOAD address, permission, memory size and file byte unchanged. This remains
a host-built test fixture, not final native release or installer qualification.

The GPT fixture builder's `--multiuser-crypto` option supplies this automatic
rc script for the current loader's ordinary multiuser boot. The initial run
used the old single-user fixture expectation and failed that harness assertion
after completing crypto; it is superseded by the explicit multiuser run.

For the follow-up native build, use
`build/drivers-gpu-dma-alias-incremental-updates.img`, which also includes the
updated native build helper. It preserves timestamps of generated Makefile,
ioconf and header files only when config produces byte-identical contents.
This avoids invalidating every object solely because config rewrites Makefile;
changed configuration/header contents still trigger their normal dependencies.
`tools/check-kernel-config-timestamps.py` checks unchanged, changed, new and
removed outputs and excludes symlinks from timestamp restoration. The helper
was verified inside the new FFS payload; actual native incremental completion
remains pending the current build.

**Native update timestamp finding:** `drivers-gpu-dma-alias-native` completed
but reported `bsd` up to date: the host DMA-source timestamp predated the guest
object built during the long initial run. Its output is not evidence that the
DMA fix was compiled. The update builder now compares source contents before
copying and refreshes timestamps of changed/new files. A generated-script test
verified both changed/new freshness and unchanged-file behavior.

The effective retry is `drivers-gpu-dma-fresh-native`, using
`build/drivers-gpu-dma-fresh-updates.img` and the original completed
`build/drivers-gpu-native-result.img`. Do not use the ineffective intermediate
image: it contains new source text with old objects, defeating content-only
comparison. Require evidence of `bus_dma.c` recompilation and a new link before
exporting `build/drivers-gpu-dma-fresh-native-result.img`.

## Native expanded graphics and input integration

`expanded-native-xorg-final` passed installed EFI boot on four KVM CPUs with
the native expanded kernel and the previously installed Xenocara sets. Checks
covered VirtIO framebuffer identity/geometry/mmap and host pixels, xHCI USB
keyboard/mouse press/release/motion, Xorg wsfb readback and host scanout, X11
input delivery, and software OpenGL rasterization through llvmpipe. Captures
are `build/expanded-native-xorg-final-{kernel,display}.png`. The harness waited
for background kernel relinking, observed synced shutdown and exited zero;
there was no `splassert:` or relink failure. AMD hardware acceleration remains
unvalidated: software GLX and VirtIO scanout do not establish AMD operation.

The first attempt timed out because the harness failed to recognize a complete
readiness line following a kernel LF/CR message. No input was injected. The
retry exercised all device checks but exposed the same issue in its completion
marker. Console handshakes and input completion now accept both kernel LF/CR
and terminal CR/LF line endings while rejecting incomplete or inline markers.
The actual failed log and synthetic positive/negative cases passed the host
marker check. Shutdown waits for background relinking even after a failed guest
check, so test failures no longer terminate that unrelated background work.
The final run above validates the corrected harness end to end.

## Expanded native EFI limits

The first installed boot of the unstripped native expanded kernel exposed two
limits that the smaller cross-built EFI fixture did not reach: a 64 MiB kernel
file limit and a 16 MiB symbol-copy limit. The native image is about 148 MiB;
its retained symbol/string payload is 19,422,928 bytes. The loader's FFS and ESP
paths now share a 256 MiB file cap, and loader/kernel handoff share a 64 MiB
symbol cap in `bootinfo.h`. ELF section bounds, symbol-table validation and
allocation failures remain enforced.

`tools/check-efi-symbol-bounds.py --kernel build/drivers-gpu-dma-fresh-native-export/bsd`
passed exact-cap acceptance, over-cap rejection, malformed link/size/entry
metadata, allocation failure, and actual native-symbol retention. Matching
native rebuilds `native-efi-large-symbol` and
`drivers-gpu-large-symbol-native` both completed with synced shutdown. The
matching export has 1,526 relink objects and passed the symbol-bounds test with
19,422,928 bytes retained. SHA256 values:

* bsd: `8fdd9a0ad053b5c7b28ac58f69671ee463f8525fdf0d63cdd6d73b3079fb773b`
* kernel.tgz: `e9075ff42c2d861ab3d9471eec980d985766d7e26cc4d9ca364f8022e8be6b1c`
* native EFI loader: `fd62550a9299432f834e1e70c0242d8854c9e9b3e014a3883880d2f469c94db0`

`installed-drivers-large-symbol-update` installed this export and refreshed
`/usr/mdec/BOOTLOONGARCH64.EFI` on a disposable installed disk whose ESP already
contains the matching native loader. It passed and shut down cleanly. The next
boot, `installed-drivers-large-symbol-relink`, reached `EFI_SYMBOLS_OK` and
`OpenBSD 8.0 (DRIVERS.GPU) #2`, then multiuser startup. The installed checks subsequently passed: native compilation,
PF allowed/blocked/restored traffic, NFSv2/UDP and NFSv3/UDP/TCP, `/dev/ksyms`
and `kvm_mkdb`, and eight parallel workers across four CPUs exercising COW,
mappings and floating point. Explicit randomized relinking changed `/bsd`,
passed the kernel checksum check and reported success. The runner exited zero
after synced shutdown. The separate `installed-drivers-large-symbol-reboot`
boot passed its functional checks but shut down while rc's next background
relink was still running, producing `reorder_kernel: failed`. Its original
harness result is therefore insufficient for a clean relink/reboot gate.

The harness now waits for background relinking before shutdown and rejects
`reorder_kernel: failed` anywhere in the completed console log. The corrected
`installed-drivers-large-symbol-reboot-wait` run additionally checks the current
relink success log and `/bsd` checksum. It passed all required checks and
exited zero after synced shutdown, without a relink failure or interrupt-priority
assertion. Thus the native expanded kernel, randomized relink output and matching
native EFI loader have passed installed KVM boot validation. This does not
validate physical AMD, Wi-Fi or other unavailable hardware, nor replace the
pending consistent compiler/world rebuild and release integration.

The installed-release harness now also fails on `splassert:` diagnostics, as
the direct-boot harness already does. The completed installed run contains no
such diagnostics. Earlier installed attempts `installed-drivers-native-relink` and
`installed-drivers-large-loader-relink` failed at these limits and are not
successful native boot evidence.

## Corrected native kernel export

`drivers-gpu-dma-fresh-native` completed successfully after explicitly
recompiling `bus_dma.c` and `vers.c` and relinking the kernel. Its runner exited
zero after synced shutdown and saved `build/drivers-gpu-dma-fresh-native-result.img`.
The saved DMA source matches the current overlay byte-for-byte. Export produced
`build/drivers-gpu-dma-fresh-native-export/{bsd,kernel.tgz,SHA256}` with 1,526
matching relink objects. SHA256 values:

* bsd: `06422d5d22114c41c689d4519efd85597404e02060560d39ee6085c6c5df1cf3`
* kernel.tgz: `3837647795f394e7d83d27ffa9bfca5a4076bce76a4b62a1081d3d1b22a1d3a7`

The exporter now accepts internal hyphens in object basenames for DRM's
`dma-resv.o`, while still rejecting paths and duplicate names. The installed
SMP/relink fixture accepts an explicit expected DRIVERS configuration and still
checks the exact running configuration. This export was superseded by the
matching larger-symbol kernel and EFI loader described above; its installed
boot attempts exposed the loader limits rather than validating native boot.

## Native candidate build

The initial `drivers-gpu-native` run has completed: native BSD make compiled and
linked `DRIVERS.GPU`, checked entry/main symbols and up-to-date status, archived
matching relink objects, synced and powered down. The host runner exited zero
and saved `build/drivers-gpu-native-result.img`. Extracting
`/bsd.drivers.gpu.native` verified a 154325640-byte LoongArch ELF executable.
Evidence: `build/drivers-gpu-native-{test,validation}.log`.

This initial result predates the DMA correction. The follow-up
`drivers-gpu-dma-alias-native` run uses a private copy of that completed image
and `build/drivers-gpu-dma-alias-incremental-updates.img`, targeting
`build/drivers-gpu-dma-alias-native-result.img`. It is now running. Export,
boot and installed randomized-relink validation must use the corrected result
after successful completion; none of those steps is claimed yet.


The native build/update, completion gate and kernel exporter accept `DRIVERS`
and `DRIVERS.GPU` as well as the release configurations. For example:

```sh
python3 tools/build-kernel-updates.py --config DRIVERS.GPU
sg kvm -c 'python3 tools/check-user.py qemu-system-loongarch64 build/generic-mp-native-result.img --kernel build/generic-mp-native-export/bsd --cpus 4 --kernel-irqchip off --memory-mib 8192 --source-image build/drivers-gpu-kernel-updates.img --require-native-kernel --native-kernel-config DRIVERS.GPU --save-image build/drivers-gpu-native-result.img --log-prefix drivers-gpu-native'
python3 tools/extract-generic-kernel.py --config DRIVERS.GPU --image build/drivers-gpu-native-result.img --build-log build/drivers-gpu-native-test.log --output build/drivers-gpu-native-export
```

Run the exporter only after the build runner completes successfully and saves
its result image. It checks the exact configuration success marker, shutdown,
LoongArch ELF identity, and object list before exporting the kernel and relink
archive. The installed-release harness also accepts these candidate relink archives via
`--update-kernel`. Use a disposable copy of an installed disk, update it, then
boot it again to validate the new configuration and its randomized relink.
The initial native build completed as recorded above; the corrected follow-up
run and boot/randomized-relink validation remain pending.
The retained compiler is an intermediate toolchain; final release integration
still requires the consistent current compiler and world rebuild.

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

No networking driver has been removed from these candidate batches because it
failed to compile. `network-driver-exclusions.csv` now records each of the 50
unselected network attachments with its unavailable bus/platform dependency and
upstream declaration. These exclusions apply to the current supported platform,
not to all conceivable LoongArch machines. Revisit them when adding the missing
platform infrastructure. Intel graphics is separately excluded by user request.
Other graphics, PCI storage and peripheral coverage still need further audit.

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

Other graphics drivers, native builds and broader regressions remain pending.
The current network exclusion inventory is described below; it does not cover
all non-network peripherals.

## Additional networking and display audit (incomplete)

`tools/audit-network-drivers.py --output docs/network-driver-audit.csv` scans
upstream network device and attachment declarations, including architecture
configuration files. It inventories 189 attachments; 139 are now present in the
candidate configurations. No declared PCI or USB (`uhub`) network attachment is
missing. This is declaration coverage, not 139 working drivers. The other 50
attachments have individually recorded current-platform exclusions in
`network-driver-exclusions.csv`. Per-attachment source locations and reasons are
recorded; no exclusion is inferred automatically from a compiler failure.

Twelve further PCI/USB attachments have been added to `DRIVERS`: mtd, vte, tl,
nxe, nep, wb, ste, ipw, nge, lge, mwx, and uaq. The expanded configuration is
not yet buildable: tl/wb/ste/nge/lge use the missing `vtophys` interface. Their
DMA usage must be investigated for addressability and mapping correctness before
merely introducing an address conversion. vte/nxe/nep/ipw/mwx/uaq objects compile;
that is not full-kernel or hardware validation.

`DRIVERS.GPU` now also investigates VGA, TGA and Intel DRM. VGA and TGA objects
compile after correcting TGA's misleading indentation without changing the
unconditional font unlock. Intel's include path and architecture header
self-containment are fixed. The non-x86 i915 copy path declines streaming-copy
acceleration and uses exact-length `memcpy` for unaligned copies; a host test
compiled the actual adapted functions and checked lengths 0..31, surrounding
canaries, no writes on declined acceleration and the NULL/zero capability query.
The x86 path remains guarded and retains its upstream implementation.

Intel DRM still fails on x86-specific cache controls, PAT/page-table flags,
legacy I/O, atomic user-copy helpers, ACPI references and AGP/ISA dependencies.
DG1/DG2 device IDs are present upstream, so these failures are not sufficient to
classify the entire Intel driver as inherently incompatible. Investigate and
adapt portable paths before deciding any final exclusion. No physical Intel GPU
support is claimed. The normal kernel warning settings are retained; the added
`-Wno-gnu-folding-constant` matches upstream arm64's handling of kernel build-time
assertions.

The earlier validated Radeon/AMDGPU ELF is preserved at
`build/bsd.drivers-radeon-amdgpu-tested` with the SHA256 recorded above. Its boot
results do not validate this newer expanded candidate. The source compiler log
now describes the newer failed attempt, not the earlier successful 1460-object
build. Existing release configurations remain separate.

### Intel portability follow-up

The GEN8 GPU page-table cache bits now use explicit device-format values (PWT
bit 3, PCD bit 4, PAT bit 7), matching the upstream amd64 values without depending
on host page-table definitions. Intel DRM activation now guards its ACPI S4 state
lookup with `__HAVE_ACPI`, retaining normal suspend/resume otherwise. Targeted
cross-compilation of `gen8_ppgtt.o` and `i915_driver.o` succeeded; evidence is
`build/intel-portability-objects.log`. This does not establish a full Intel DRM
link or hardware operation.

`PG_PMAP_WC` in the remaining Intel paths marks device-backed `vm_page` objects
before userspace mapping. It is not interchangeable with the physical-address
flags accepted by LoongArch `pmap_enter`; adding an alias would not implement
correct cache attributes. That mapping integration remains pending.

### Legacy NIC DMA investigation

The five unresolved drivers are not missing only a declaration. Descriptor
allocation partially uses `bus_dma`, but packet payloads and descriptor links
are still programmed through direct physical-address conversion:

| Driver | Examples in pristine source | Outstanding requirement |
| --- | --- | --- |
| `tl` | `dev/pci/if_tl.c`: `tl_newbuf`, TX fragments and list links | Map payloads and retain descriptor bus addresses; honor 32-bit device fields |
| `wb` | `dev/pci/if_wb.c`: RX data, TX fragments/padding and links | Map all device-visible buffers and synchronize DMA ownership |
| `ste` | `dev/pci/if_ste.c`: RX/TX fragment and list addresses | Replace direct `vtophys` DMA with checked mappings |
| `nge` | `dev/pci/if_nge.c`: `nge_newbuf`, TX fragments and list links | Retain descriptor mappings and map/synchronize payloads |
| `lge` | `dev/pci/if_lge.c`: `lge_newbuf`, `lge_encap` | Use descriptor/payload DMA mappings and correct high address words |

For example, `lge_newbuf` clears the high fragment address and truncates the
payload address into the low field; `lge_encap` does the same for transmit
fragments. Its descriptor ring already has a DMA map allocated during attach,
but submissions bypass the map's bus address. A bare `vtophys` implementation
would conceal these addressability problems. These drivers remain candidates
pending a complete DMA conversion, not qualified release drivers or final
exclusions.

## CardBus, PCMCIA and SDIO candidates

The network inventory now includes every declared PCI, USB, CardBus, PCMCIA and
SDIO network attachment. `DRIVERS` adds the PCI CardBus bridge, slot and PC Card
buses, all 21 CardBus/PCMCIA Ethernet/Wi-Fi attachments, PCI SDHC and Realtek SD
hosts, and `bwfm` at SDMMC. All new driver objects cross-compile. The complete
candidate still fails on the five legacy PCI DMA drivers described above; it
has not linked or booted with these additions.

The LoongArch rbus adapter shares the existing PCI extents (retaining occupied
BARs and firmware holes), clamps CardBus bridge windows to 32-bit addresses,
and reverses direct-window mappings including the PCI I/O translation before
freeing resources. `pci_intr_line` exposes the mapped INTx PCH input used by
CardBus event counters and child attachment arguments. No interrupt routing is
replaced. FDT interrupt enable/disable dispatches to the owning controller's
callbacks using its private cookie, matching upstream RISC-V; a missing callback
is asserted rather than silently ignoring an interrupt mask request. SDIO selects
the GPIO and FDT interrupt services it references. No FDT backend or physical
Wi-Fi operation is established by this change.

Validation: `tools/check-rbus.py` checks missing/out-of-range resources, 32-bit
limits, shared parent extents and cached/uncached translated unmapping;
`tools/check-fdt-intr.py` additionally verifies enable/disable callback ownership.
Both pass. `build/drivers-cardbus-sdio-compile.log` records the cross-build with
only tl/wb/ste/nge/lge compilation failures. New attachment/core objects,
`pccbb.o`, `rbus_machdep.o`, `sdhc_pci.o`, `rtsx_pci.o`, `if_bwfm_sdio.o`,
`fdt_intr.o` and `ofw_gpio.o` exist. No virtual or physical test is claimed for
these added devices, and release GENERIC/GENERIC.MP are not yet expanded.

## Additional framebuffer audit

`cfxga` (IODATA CompactFlash VGA) and its wsdisplay attachment are now in
`DRIVERS.GPU`. The unmodified upstream `dev/pcmcia/cfxga.c` cross-compiles to a
LoongArch object (`build/drivers-cfxga-objects.log`). This is object evidence only;
no kernel link or device operation is claimed. DisplayLink `udl` was already in
the original compiled/linked DRIVERS batch; VirtIO display has the virtual tests
listed above. VGA and TGA remain object-tested candidates alongside DRM.

Do not equate the upstream `dev/pci` list with the entire portable graphics
inventory. Architecture trees also contain PCI framebuffer attachments that need
individual review. For example, `arch/powerpc64/dev/astfb.c:84` requires a PCI
Open Firmware node; its attach routine consumes firmware-assigned addresses and
width/height/depth properties, with no mode-setting implementation. The current
LoongArch PCI chipset has no such node mapping (`PCITAG_NODE` is zero). This
specific firmware framebuffer attachment is excluded from the current candidate
because the required firmware interface is unavailable; that is not a claim
that ASPEED PCI hardware is inherently incompatible with LoongArch.

The Loongson `smfb`, `sisfb` and `radeonfb` implementations remain pending audit:
they contain early-console and/or MIPS direct-address/platform dependencies.
Their location in an architecture directory alone does not justify excluding
them. Neither these pending items nor the remaining Intel errors are counted as
completed graphics coverage.

### Intel GMCH and width-check follow-up

`intel_ggtt_gmch.c` is now guarded by `CONFIG_X86`, matching its existing upstream
header. On non-x86 that header returns `-ENODEV` from GMCH probe/enable; the legacy
Intel integrated northbridge path is unavailable. This does not exclude discrete
Intel PCI GPUs or replace their implementations with success stubs. The GMCH
translation unit now cross-compiles (`build/intel-gmch-objects.log`); this is not
evidence of functioning GMCH hardware or a complete Intel driver.

The DRM compatibility `overflows_type` macro no longer forms a full-width shift
when source and destination widths match. It preserves the upstream unsigned
width-check and short-circuit evaluation semantics. The host check
`tools/check-drm-overflow.py` exercises all 8/16/32/64-bit width pairs, boundary
values, type and variable destinations, and single/zero evaluation of the input.
GCC and Clang pass at O0/O2 with warnings as errors. The targeted `i915_gem.o`
build no longer reports shift errors, but still fails on atomic user-copy helpers
and x86 cache-line metadata (`build/intel-gem-followup-objects.log`). No complete
Intel build is claimed.

## Network exclusions and current non-Intel build

The reviewed network inventory accounts for all 189 upstream Ethernet/Wi-Fi
attachments: 139 configured and 50 excluded from the current platform. Exclusions
are keyed by both driver and attachment bus: for example, excluding `hme` on SBus
does not exclude its configured PCI attachment, and excluding ISA `ne` does not
exclude PCMCIA `ne`. ISA/ISAPnP/EISA, Sun/DEC/Apple/HP/Octeon/LUNA buses, Xen and
Hyper-V guest interfaces, and unimplemented ACPI/FDT network platform paths have
individual reasons in `network-driver-exclusions.csv`. The portable FDT MAC cores
are not declared inherently incompatible; they require future bus/controller,
clock/reset/pinctrl/interrupt integration for the actual platform.

The audit tool rejects duplicate or unexplained exclusions, exclusions of a
configured attachment, removed upstream attachments, and changed declaration
locations requiring review. Its regenerated output is reproducible. This is
source/dependency accounting, not a claim that all configured drivers build or
that all excluded hardware is impossible to support.

After Intel removal, the full `DRIVERS.GPU` compile attempt reports errors only
in `tl`, `wb`, `ste`, `nge`, and `lge`, all related to direct physical-address DMA
usage (`build/drivers-gpu-no-intel-compile.log`). It has not linked or booted.
In particular, `ste` allocates its descriptor ring with ordinary `malloc`, then
uses `vtophys` for both descriptor links and packet fragments. It needs retained
bus-DMA maps, device-addressable ring allocation, mapping lifetime/error cleanup,
and synchronization across packet ownership transitions. A plain `vtophys`
implementation would leave those requirements unsatisfied. This work is pending,
not a reason to exclude these five drivers.

### ste DMA conversion: descriptor allocation stage

The first `ste` conversion stage replaces the ordinary descriptor-ring allocation
with `bus_dmamem_alloc`/coherent mapping and a retained bus-DMA map. The entire
contiguous ring must fit the chip's 32-bit address space. Five descriptor-address
conversions now use the DMA segment base plus the descriptor offset. Every
allocation/map/load failure unwinds resources in reverse order.

`tools/check-ste-dma.py` compiles the actual allocator and driver structures with
a fault-injecting DMA backend. It checks all four allocation failure stages,
cleanup order, zeroing, multi-segment rejection, addresses above 4 GiB, a ring
crossing 4 GiB, the exact last-byte boundary and descriptor offsets. It passes.
The targeted cross-compile now reports only the two packet-buffer `vtophys`
sites (`build/ste-dma-ring-compile.log`), down from seven ring/payload sites.

This is deliberately recorded as an incomplete driver conversion: packet DMA
mapping/lifetimes and ownership synchronization still need implementation. No
complete `ste` object, kernel link, virtual-device test or physical-device test
is claimed. Release GENERIC/GENERIC.MP do not select this driver.

### ste packet DMA conversion

The packet stage is implemented and `if_ste.o` now cross-compiles as LoongArch
ELF. RX and TX have retained DMA maps; RX loads a spare map before releasing the
old mapping, so allocation/mapping failure preserves the active receive buffer.
TX uses DMA scatter/gather segments, retries fragmentation failure through
`m_defrag`, and rejects unrepresentable/empty segments. Packet addresses and
lengths are checked against the chip's 32-bit address and fragment-length limits.

RX/TX descriptor reads and publication now synchronize the descriptor mapping.
Payload mappings synchronize before device use and after completion, then unload
before buffers are freed. RX errors re-arm the existing buffer. Stop resets the
engine before synchronizing and unloading active packet mappings. Partially
created packet-map sets are destroyed if attachment fails. This remains a
candidate driver: no physical Sundance/D-Link Ethernet hardware has been tested.

Validation:

* `tools/check-ste-dma.py`: descriptor allocation/boundary tests still pass.
* `tools/check-ste-packet-dma.py`: compiles actual driver helpers/structures and
  injects failure at each of the 193 packet-map creation positions. Tests cover
  mbuf/cluster/map allocation failures, invalid RX mappings, preservation of the
  old RX mapping, successful replacement, address/length boundaries, empty and
  excessive TX segments, defrag failure/retry, and actual RX/TX completion
  routines. The mock DMA backend rejects freeing an mbuf while it is mapped.
  All cases pass; these are host tests, not virtual NIC hardware tests.
* `build/ste-packet-dma-compile.log`: successful driver-object cross-compile;
  the ELF machine field is LoongArch (258).
* `build/drivers-after-ste-compile.log`: the full DRIVERS compile attempt now
  fails only in `tl`, `wb`, `nge`, and `lge`. It has not linked or booted.

The earlier descriptor-stage limitation above is superseded by this packet
conversion. Release GENERIC/GENERIC.MP remain unchanged pending integration and
hardware qualification. Other legacy-driver conversions are still required.

## Installer network-model coverage

RAMDISK now selects `rl`, `re` and `rlphy`, matching the release kernel's
Realtek PCI support. The installer network harness accepts VirtIO, e1000,
e1000e and RTL8139 models and tests their actual interface names. Its default
remains VirtIO over EFI media; a new direct-kernel option supports isolated
installer-kernel validation. Kernel interrupt-priority assertions are failures.

The updated RAMDISK cross-build compiled/verified 395 objects and linked. The
existing native installer filesystem was extracted, embedded in the new kernel
and extracted again byte-for-byte. Direct KVM installer boots passed DHCP,
rejection of an unknown TLS certificate, trusted HTTPS retrieval and the digest
of a 256 KiB payload on all four NIC models. Logs are
`installer-{rtl8139,virtio,e1000,e1000e}-network`. RTL8139 attaches as `re`; this
does not establish physical `rl` or Realtek hardware validation. A new 64 MiB
GPT/FAT16/FFS1 image was then assembled in a guest, checked with fsck and exact
loader/kernel comparisons, and exported as
`build/installer-miniroot80-nic-cross.img`. Its EFI RTL8139 boot repeated the
DHCP/TLS/digest checks successfully and shut down cleanly
(`installer-rtl8139-efi-network`). This combines a cross-built RAMDISK kernel
with native installer programs and the native EFI loader; native installer-kernel
rebuilding and final release integration remain pending.

## Native installer kernel and EFI media

`ramdisk-nic-native` completed the RAMDISK build with native BSD make/compiler,
verified its entry/main and embedded-root symbols, and saved
`build/ramdisk-nic-native-result.img` after synced shutdown. The extracted
LoongArch ELF has SHA256
`e1ba956b6cb680dce749e097fb3e6e4fb4980d502d4478fde7e7a41fd57c439f`.
The saved RAMDISK configuration, bootinfo, machdep and bus_dma sources match the
current overlays exactly. Embedding the retained native installer filesystem
and extracting it again produced identical filesystem bytes.

The resulting `build/bsd.installer-nic.native` has SHA256
`09e7f559d9c3cd718f193c246642852572a32493f04af8492bc725d6e8ee4f3b`.
All four direct KVM NIC tests passed DHCP, untrusted-certificate rejection,
trusted HTTPS retrieval and the 256 KiB payload digest; logs are
`installer-native-{rtl8139,virtio,e1000,e1000e}-network`.

`installer-native-nic-media` assembled and checked a 64 MiB GPT/FAT16/FFS1
image with the native EFI loader and native installer kernel. The exported
`build/installer-miniroot80-nic-native.img` has SHA256
`57836c38f7ff2edd468772d554f92296aa18cba2729cb5914fc53b2f71e499b6`.
Its RTL8139 EFI network check passed, and a separate boot passed GPT/ESP
preparation, FFS2 creation, loader hash verification and fsck on a disposable
target. Both guests shut down cleanly. Logs are
`installer-native-rtl8139-efi-network` and `installer-native-nic-disk`.

This closes the native installer-kernel rebuild pending above, but retains
the earlier native installer programs and filesystem. It is development media,
not qualification of refreshed final release sets or the pending consistent
compiler/world build. No physical hardware validation is implied.

## Native expanded GENERIC.MP export

`generic-mp-expanded-native` completed native compilation/linking under the
release configuration name, verified entry/main and up-to-date status, archived
the relink objects, synced and shut down. The runner exited zero and saved
`build/generic-mp-expanded-native-result.img` (later removed after the corrected
audio checkpoint superseded it). Export reconstructed the exact
1,526 required relink objects into
`build/generic-mp-expanded-native-export/{bsd,kernel.tgz,SHA256}`. SHA256:

* bsd: `50b6ef75e6b89ad27d6c7c85297935be86e92bc7c8770b33cf06a96e58e3cae1`
* kernel.tgz: `25b6a67d5971f809bdf7ed874125396a26f67e5d0233910f5abf0acf46de126d`

The saved-source audit matches 161 current kernel overlay files. The only
difference is RAMDISK's later Realtek attachment update; that configuration
is not included in GENERIC.MP. The exported kernel passed the actual EFI
symbol-copy bounds check with 19,422,928 retained symbol bytes.

Installation is running on a fresh copy of the previously qualified installed
runtime, `build/installed-generic-expanded.img`. Its ESP contains verified
native EFI loader copies at both fallback and OpenBSD paths. The update also
refreshes `/usr/mdec`, installs the matching kernel/archive and runs relinking.
Log prefix: `installed-generic-expanded-update`. Boot and SMP/PF/NFS/symbol/
relink checks of this release-named kernel remain pending; the earlier
DRIVERS.GPU results do not substitute for this gate.

## Expanded GENERIC.MP installed and virtual-device tests

`installed-generic-expanded-update` installed the matching native export and
loader source, relinked and shut down cleanly. The next EFI boot,
`installed-generic-expanded-relink`, passed PF allowed/blocked/restored TCP,
NFSv2/UDP and NFSv3/UDP/TCP, `/dev/ksyms` and kvm_mkdb, and four-CPU/eight-worker
COW/mapping/FP checks. Explicit randomized relinking changed `/bsd`, passed its
checksum check and completed before clean shutdown.

The next boot, `generic-expanded-xorg`, verified the exact GENERIC.MP identity
and four online CPUs, kernel symbols, VirtIO framebuffer identity/geometry/mmap,
host pixel capture, USB keyboard/mouse events, Xorg wsfb readback and host
scanout, X11 input events and software GLX rasterization through llvmpipe. It
waited for background relinking and shut down cleanly. Captures are
`build/generic-expanded-xorg-{kernel,display}.png`.

`generic-expanded-native-{virtio,vioscsi,ahci,nvme,xhci,ehci,ohci,uhci-highmem}-{write,read}`
passed all sixteen four-CPU KVM runs: FFS writes, reboot persistence, readback
and fsck. UHCI used 8 GiB RAM. Native e1000e and RTL8139 TCP transfers also
passed with four CPUs and 8 GiB RAM; VirtIO passed IPv4 and IPv6 transfers
under the same resource settings. Every exchange checked 262144 bytes in each
direction on both host and guest. Logs use the prefixes
`generic-expanded-native-{e1000e-highmem,rtl8139-highmem,virtio-ipv4,virtio-ipv6}`.

The initial HD Audio test failed for this expanded release kernel. In
`generic-expanded-audio`, azalia/audio attached and reported the requested
format, but normal sndiod playback failed with `audio0: failed to start playback`.
The guest check failed and the runner exited nonzero. A separate run with QEMU
HD Audio diagnostics reproduced it as `generic-expanded-audio-debug`. Earlier
small-kernel audio passes do not supersede this observed failure. All results
here concern virtual devices; physical hardware remains unvalidated.

### Polled HD Audio response acknowledgement

`generic-expanded-audio-debug` reproduced the playback failure with QEMU
controller tracing. The first format command received response 0x23, but the
next stream/channel command stopped at `rirb count reached`. The driver polled
RIRBWP 5000 times before the interrupt handler finally acknowledged RINTFL and
allowed the queued command to run. Stream reset had already completed; this
evidence identifies response acknowledgement as the immediate failure.

The azalia overlay now calls its existing RIRB handler after normal polled
responses, under the same audio lock. This acknowledges the consumed response
and preserves/drains unsolicited events using the existing queue and timeout
handling. The cold path retains its earlier acknowledgement. No architecture
interrupt-routing or unrelated driver changes were made.

`tools/check-azalia-polled-responses.py` extracts the actual command/response
and RIRB-handler functions. Its response-throttled controller model reproduces
the old second-command timeout and passes with the change, including wraparound,
null response destinations, unsolicited events before/after the response and
missing-response timeout. This is a host model, not physical-device evidence.

`generic-mp-audio-response-native` explicitly recompiled azalia.o and vers.o,
linked GENERIC.MP, passed native build checks and saved its result after synced
shutdown. The saved azalia source matches the overlay. Export produced 1,526
matching relink objects. Installation, relinking and synced shutdown passed as
`generic-audio-response-update`. The installed updater now
allows the same 300-second background-relink wait as shutdown, since observed
expanded-kernel relinks exceed the previous 60-second update wait.

`generic-audio-response-playback` booted the corrected GENERIC.MP through EFI
with four CPUs under KVM. Normal sndiod playback passed, followed by clean
shutdown after background relinking. Host analysis of the captured WAV verified
2.000 seconds of signal, 479 Hz (480 Hz fixture tolerance), and stereo correlation
-1.000000. The same boot passed PF allow/block/restore traffic, NFSv2/UDP,
NFSv3/UDP/TCP and kernel-symbol checks. This resolves the observed QEMU playback
failure; physical HD Audio controllers remain unvalidated.

The corrected native export has kernel SHA256
`73034c232fb26eca5c61152b22a59596aa06d366c728bda86d00bfa95d761b3f`
and matching relink archive SHA256
`d4df8c5884830cce0111dabdeeba874daa40ad346b4013ac8fc9816a1ada40e6`.

### Native GENERIC build with the audio correction

The native single-CPU release configuration completed its separate
`generic-audio-response-native` build, then an incremental build incorporating
the idle correction as `generic-idle-native`. Both passed native checks and
synced shutdown. The current saved checkpoint is
`build/generic-idle-native-result.img`; its export contains 1,526 matching relink
objects in `build/generic-idle-native-export`. The superseded audio-only
checkpoint was removed after the corrected checkpoint and export were verified.
The coverage CSV now records native GENERIC compilation alongside GENERIC.MP;
this does not promote untested devices to virtual- or physical-hardware passes.

The separate installed GENERIC test initially failed in EFI because the copied
integrated template retained the older loader's kernel-size limit. Its loader
matched `BOOTLOONGARCH64.symbols.native.EFI` (SHA256
`6ffe2ea7f96421a6f436cdb184c552732934dc25edc82891fcb4eba21e184799`).
Only four bytes differ from the already-validated large-symbol loader. The test
ESP was updated to that validated loader and reread byte-for-byte; the next run
also refreshes `/usr/mdec/BOOTLOONGARCH64.EFI`. The failed
`generic-idle-up` logs remain evidence, not a boot pass. The retry
`generic-idle-up-current-loader` requires exact `GENERIC#25`, one online CPU,
randomized relinking, service checks and captured playback; results are pending.

### Repeated audio playback: waveform integrity failure

`generic-audio-response-restarts` completed ten sndiod restart/playback cycles
with the corrected native GENERIC.MP, four KVM CPUs, background kernel relinking,
and concurrent native compiler/kernel builds. Every client completed its writes
and reported playback progress; the guest passed its check and shut down cleanly.
However, host waveform validation failed and this is not a full audio pass.

The ten expected two-second samples produced eleven active regions. Sample five
was split into 20,160 and 75,297 active frames separated by about 1.30 seconds;
sample nine contained only 93,952 active frames (about 43 ms short). Other samples
contained 96,000 active frames. The earlier single-sample pass remains valid for
that run, but does not establish reliable repeated playback under this load.
The response-command timeout did not recur. Root cause of the waveform loss is
not yet established. A diagnostic run waits for background kernel relinking to
finish before repeating the cycles and prints audioctl counters after each:
`generic-audio-response-restarts-after-relink`.

`tools/build-audio-check.py` now supports `--repetitions 10 --restart-sndiod`
with `--sndiod`, and `tools/check-audio-wav.py --repetitions 10` checks each
separate signal with the same duration/frequency/stereo limits. The default
one-cycle fixture is unchanged. The repeated generated fixture matches the
running test apart from its progress-marker names. Host checks accepted ten
synthetic signals, rejected the wrong expected count, and retained the earlier
single-sample WAV pass. No thresholds were relaxed to accept the failed capture.

`generic-audio-response-restarts-after-relink` subsequently passed all ten
cycles after waiting for the installed guest's background kernel relink to
finish. Each cycle reported `play.errors=0`; host analysis found ten complete
2.000-second signals at 479 Hz with stereo correlation -1.000000. The guest
shut down cleanly. Both external native build VMs remained active during this
run. This narrows the failure conditions but does not prove causation or resolve
the earlier overlap failure. A further diagnostic run records audioctl counters
and the relink process before/after each cycle without waiting for relinking:
`generic-audio-response-restarts-relink-counters`.

`generic-audio-response-restarts-relink-counters` passed all ten waveforms at
2 GiB, with `play.errors=0` after each cycle and clean shutdown. Relinking was
confirmed active before and after cycles one through five, and finished during
cycle six. Therefore relinking overlap alone is not sufficient to reproduce the
previous gaps; the intermittent failed capture remains unresolved. Neither the
passing rerun nor the zero counters erase that evidence.

The installed-system runner now accepts `--memory-mib` (default remains 2048;
values below 128 are rejected). A new eight-GiB repeated-playback test is running
as `generic-audio-response-restarts-highmem`, also recording the relink process
and audio counters. This exercises playback with guest memory above 4 GiB; it
is not yet qualified until guest completion and host waveform checks pass.

`generic-audio-response-restarts-highmem` completed with the guest reporting
8,589,934,592 bytes of physical memory and four CPUs. All ten sndiod restart/
playback cycles completed with `play.errors=0`, followed by clean shutdown.
Host waveform checks found ten complete 2.000-second signals, each at 479 Hz
with stereo correlation -1.000000. Relinking overlapped the first five cycles
and finished during cycle six. This establishes the repeated-playback pass for
this eight-GiB run; it does not establish that every DMA buffer was above 4 GiB
or resolve the earlier intermittent two-GiB capture failure.

Disk cleanup removed the superseded
`build/generic-mp-expanded-native-result.img` (about 9.8 GiB allocated), retaining
its exported kernel/archive and logs. The corrected
`build/generic-mp-audio-response-native-result.img` remains the native build
checkpoint. Neither running build uses the removed image. Host free space
returned to approximately 410 GiB.


### Audio after the idle correction

`generic-idle-audio` passed ten sndiod restart/playback cycles on the corrected
native GENERIC.MP#3 with four KVM CPUs and 8 GiB RAM, after waiting for background
kernel relinking. Clean shutdown and host waveform validation passed. Each of
the ten captured signals was 2.000 seconds, 479 Hz within fixture tolerance,
and stereo correlation -1.000000 (`generic-idle-audio-wave-validation.log`).
The earlier intermittent waveform failure remains unexplained; this new pass
does not establish its cause or physical-controller reliability.


The retry `generic-idle-up-current-loader` completed successfully with native
**GENERIC#25 and one online CPU**, using the validated larger-limit EFI loader.
PF allow/block/restore traffic, NFS, kernel symbols, explicit randomized
relinking (changed kernel hash with valid checksum), sndiod playback and synced
shutdown passed. Host analysis verified one 2.000-second, 479 Hz signal with
stereo correlation -1.000000
(`generic-idle-up-current-loader-wave-validation.log`). The installed
`/usr/mdec` loader copy was also refreshed after its download checksum check.
A follow-up boot of the relinked kernel is running as `generic-idle-up-reboot`;
that reboot result remains pending. The first failed old-loader attempt is
retained separately and is not counted as a pass. Physical audio/network
hardware remains unvalidated.


`generic-idle-up-reboot` subsequently booted the relinked native GENERIC#25
through EFI, required one online CPU, passed native compiler/network and
kernel-symbol checks, verified the installed loader digest and kernel checksum,
and shut down cleanly after background relinking. This completes the separate
native GENERIC boot/relink/reboot check for the current checkpoint. Its tested
HD Audio attachment is recorded separately from untested USB audio attachments
in the coverage CSV. Final consistent world/release/media rebuilds and their
fresh-install/upgrade tests remain outstanding.


The refreshed development EFI installer media is
`build/installer-miniroot80-idle-native.img` (64 MiB), SHA256
`ddbe8ab07638b8bbcbe01bfc89da2d1b9326dd0bc8f5f85439b6678bdfa28059`.
Native media assembly verified GPT, FAT16 loader and FFS1 kernel content, then
synced and shut down (`installer-idle-media`). Its EFI boot passed VirtIO DHCP,
untrusted-certificate rejection, trusted HTTPS and the 256 KiB payload digest
(`installer-idle-efi-network`). A separate EFI boot passed installer GPT/ESP
hooks, FFS2 creation, loader hash verification, fsck and clean shutdown on a
disposable target (`installer-idle-disk`).

This carries the current idle-corrected native RAMDISK kernel and the validated
large-limit native EFI loader. It deliberately retains the earlier native
installer userland; it is development media, not the final consistent release
or proof of final-set installation/upgrade. The compiler/runtime/world rebuild
and subsequent refreshed userland, sets and media acceptance remain pending.
