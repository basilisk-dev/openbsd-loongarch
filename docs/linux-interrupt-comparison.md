# Desktop interrupt comparison with Linux

Reviewed 2026-12-10 against port commit `e3aeae9`. This is an investigation
record, not a claim that physical USB input is fixed.

## Physical result and register-width correction, 2026-12-12

`/tmp/IMG_0290.jpg` shows that the previous lifecycle/SCI changes did not restore
USB input. The physical probe reports `source=iocsr-1140 sent=1 hits=1` at
round 3. Total dispatch is 1, entirely accounted for by probe vector 64 in
bank 2; banks 0 and 1 have no calls. PIC IRR is `0007008000010000`, ISR is
`0007000000010000`, and polarity is zero. Timers and userspace remain alive.
This confirms the injected CPU-side vector works, while chipset requests have
not reached device handlers. It does not validate USB DMA or all EIO vectors.

The next candidate replaces native 64-bit bridge accesses with low/high 32-bit
accesses. The [7A register manual, section 5.2](https://loongson.github.io/LoongArch-Documentation/Loongson-7A1000-usermanual-EN.html)
defines the interrupt bitmap registers as separate 32-bit words, including HT
message enables at offsets `0x40` and `0x44`. Linux's
[`pch_pic_reset()` and interrupt callbacks](https://github.com/gregkh/linux/blob/v7.1.13/drivers/irqchip/irq-loongson-pch-pic.c)
use `writel`/`readl` for these pairs. Our `bus_space_write_8` actually issues a
native 64-bit store; it does not split it. Unsupported access width could leave
message forwarding or the upper USB interrupt bank improperly programmed.
The photo does not establish that this happened: it lacks HT-enable readback.
This is a source-supported correction, with physical causality still unproven.

All PIC bitmap initialization, mode updates and diagnostic reads now use
32-bit transactions. Runtime per-bank masking already did so. Vector and route
byte writes, ACPI-derived addresses, and device drivers are unchanged. The
final diagnostic round now includes `mask` and `htmsi` readback, so those values
can be reported without capturing the early scrolling output. Paired status
reads are snapshots, not atomic 64-bit samples.

The regression model previously split a mocked 64-bit store, hiding this
hardware distinction. It now exposes only 32-bit PIC accessors, checks distinct
low/high patterns and mode preservation across sources 31, 32 and 63, and gates
message delivery on HT enables in both banks. The earlier lifecycle tests
remain. KVM cannot establish whether a physical bridge accepts 64-bit accesses.

## Fix candidate, 2026-12-12

The implementation now addresses the PIC message lifecycle rather than only
adding diagnostics. Level sources are masked at the bridge during service,
while their EIO receiver remains enabled. Received messages are acknowledged
before callbacks. Before a level source is unmasked, its bridge latch is
cleared so that an asserted source can send another message. Edge sources stay
enabled during callbacks, with EIO acknowledgment preceding bridge clear.
This follows the hardware sequence used by Linux's PCH PIC and EIO drivers,
adapted to OpenBSD's shared-handler and teardown locking.

The port tracks actual bridge unmask state so adding a shared handler or
changing another source does not clear an unrelated pending request. Removing
the final handler leaves the source masked even if its callback is finishing.
Unused EIO vectors remain disabled; this patch does not indiscriminately enable
all vectors or change the existing vector allocation scheme.

Initialization also supplies all sixteen node-map entries and explicitly
selects fixed bridge routing with AUTO0/AUTO1 disabled. Controller addresses
and CPU input still come from ACPI. Existing topology restrictions remain;
there are no motherboard identifiers or guessed HT forwarding-register writes.

SCI attachment now uses the FADT interrupt number with level/high polarity.
The previous level/low default inverted an otherwise idle source on this
desktop (source 47 was pending in the earlier capture). Linux's
[`lpic_gsi_to_irq()`](https://github.com/gregkh/linux/blob/v7.1.13/drivers/irqchip/irq-loongarch-cpu.c)
supplies level/high for PCH GSIs when ACPI looks up an unmapped interrupt;
[`acpi_os_install_interrupt_handler()`](https://github.com/gregkh/linux/blob/v7.1.13/drivers/acpi/osl.c)
uses that lookup for SCI. This also agrees with the working host's zero PIC
polarity readback. Explicit resource flags for other ACPI devices are preserved.
The SCI regression in `tools/check-acpi-pci.py` exercises the actual attachment
and flag translation, including skipping hardware-reduced ACPI.

`tools/check-intc-delivery.py` executes the actual C initialization, enable,
GSI establishment and dispatch functions against a latched-message model.
It checks repeated level interrupts, asserted-source replay, shared handlers,
a concurrent-state-change simulation, retirement, edges arriving during
callbacks, MSI arrivals during callbacks, and a partial wired bank. The model
does not substitute for physical validation. The older evidence and comparison
table below describe the pre-fix checkpoint.

## Reference and scope

The working host runs `7.1.13-aosc-main-4k`, package
`linux-kernel-7.1.13` version `7.1.13-1`. Its firmware identifies itself as
EDK II EFI 2.7, Loongson-FwSdk-V5.0.0428-stable202602, with native LoongArch
MADT entries. The kernel log contains no BPI conversion messages.

The comparison uses the version-pinned Linux sources:

- [EIO controller](https://github.com/gregkh/linux/blob/v7.1.13/drivers/irqchip/irq-loongson-eiointc.c)
- [PCH PIC](https://github.com/gregkh/linux/blob/v7.1.13/drivers/irqchip/irq-loongson-pch-pic.c)
- [PCH MSI](https://github.com/gregkh/linux/blob/v7.1.13/drivers/irqchip/irq-loongson-pch-msi.c)
- [Architecture IRQ setup](https://github.com/gregkh/linux/blob/v7.1.13/arch/loongarch/kernel/irq.c)

The public [AOSC recipe](https://github.com/AOSC-Dev/aosc-os-abbs/blob/stable/runtime-kernel/linux-kernel/spec)
also specifies 7.1.13-1. Selected relevant downstream patches were inspected,
including 0024, 0026, 0037, 0044, 0077, 0078, 0182, 0297, 0367 through 0374,
and 0387. This is not an audit of all 450 patches or proof that the public
recipe exactly reproduces the installed binary. Downloaded references and
their SHA256 manifest remain under ignored `build/linux-irq-reference/`.

## Evidence already available without another boot

The last physical photograph, `/tmp/IMG_0282.jpg`, shows both EHCI sources
pending at the bridge PIC, no EIO pending bits, no external dispatch, and
working timers/userspace. USB input remains unavailable. This narrows the
observed failure to interrupt delivery; it does not establish that all USB
DMA or descriptor handling is correct.

Read-only Linux register snapshots are retained in
`build/host-pic-readback.log` and `build/host-eio-readback.log`. These were
obtained through read-only mappings, without changing controller registers.
They are observations of a running system, not an atomic boot-time trace.
In particular, MMIO EIO readback is not a direct IOCSR read on a chosen CPU.

| Area | Working Linux/source | Port at this checkpoint | Assessment |
| --- | --- | --- | --- |
| EIO CPU pin / boot-core routing | `02020202` / `01010101` observed | Same in physical diagnostics | These settings agree. |
| EIO BOUNCE | All bits enabled | All bits enabled after `f330b99` | Earlier mismatch corrected; insufficient by itself. |
| EIO node map | Complete identity map; first words `00020001`, `00080004` observed | Only first word programmed to `1` | Incomplete initialization; causality for node-zero USB not established. |
| EIO enable | All vectors enabled; mask callbacks do nothing | Only established vectors enabled; active wired vectors temporarily masked | Deliberate policy difference requiring lifecycle analysis. |
| EIO acknowledgment | Before device dispatch; 64-bit accesses on this host | Wired sources acknowledged after callback; 32-bit accesses | Material difference, but does not alone explain absence of the first dispatch. |
| PIC initialization | Explicit route byte `1`, zero AUTO0/AUTO1, HT message mode enabled | Programs vectors and message mode; inherits route and AUTO settings | Reliance on firmware needs review; current probe also reports AUTO settings. |
| PIC unmask | Clears the source before unmask, including level sources | Initialization clears all; handler clears edge sources | Potential stale-request/lifecycle difference; no demonstrated fix yet. |
| PIC vector numbers | Dynamically allocated; EHCI sources 48/50 use vectors 18/19 in Linux snapshot | Sources 48/50 use vectors 48/50 | Comparing interrupt numbers directly between OSes is misleading. |
| PIC polarity | Linux snapshot zero | Direct PCI sources high after `0bf19f3`; SCI remains low | USB polarity now agrees. SCI is a separate discrepancy. |

The older documented HT aperture was also read, but its meaning on this
3B6000 has not been established. Its values must not be used to justify
programming guessed forwarding registers. A denied config-page mapping was
not pursued.

## Downstream fixes checked for applicability

AOSC patch [0374](https://github.com/AOSC-Dev/aosc-os-abbs/blob/stable/runtime-kernel/linux-kernel/autobuild/patches/0374-AOSCOS-loongarch-fix-HT_RX_INT_TRANS-register.patch)
repairs interrupt forwarding for legacy BPI01000 firmware. Its code runs in
the legacy MADT replacement path, which patch 0370 gates on BPI version 1.
That prerequisite is not evidenced on this desktop. Applying its addresses
and register writes unconditionally would not follow Linux's behavior here.
Patch 0373's DMA translation repair has the same legacy-path restriction.

Other inspected patches address USB suspend/wakeup, bridge bus-master clearing
during kexec, PCI I/O-window alignment, Intel GPU bridge BAR allocation,
Sophgo PCIe port services, or particular PCIe power-state issues. None supplies
a demonstrated fix for the observed initial integrated-EHCI interrupt failure.
Power-management and DMA qualification remain separate unfinished work.

## Reduce the physical testing burden

Source review and read-only Linux observations should precede another physical
test. Do not require repeated full-screen photographs of unchanged output.
The existing probe image already has a bounded, keyboard-independent test;
no rebuild is needed merely to obtain its result:

`build/install80-loongarch64-irq-probe-test.img`

After about 65 seconds, the useful minimum report is the `IRQ_PROBE round=3`
line: its `source`, `sent`, and `hits` fields. A typed transcription is enough.
With `source=iocsr-1140 sent=1`, `hits=1` demonstrates receipt of the injected
CPU-side vector and directs attention toward chipset forwarding. `hits=0`
leaves CPU-side delivery or the physical trigger unresolved. This is not a
USB fix or proof of device interrupt delivery. If the line is absent, report
the last visible marker. KVM tests a different trigger (`virtual-msi`).

There is currently no serial adapter available. Linux detects onboard UARTs,
but that does not prove an accessible connector, correct electrical interface,
or a qualified OpenBSD serial-console path on this firmware. Serial capture
is therefore an optional future improvement, not a prerequisite for continuing.

Writing logs to the boot USB depends on the same USB path currently failing.
Automatic logging to an internal disk would require a designated writable
destination and functioning storage I/O; neither is established for this test.
A single video can preserve scrolling output if additional detail becomes
necessary, but it is not required for the short probe result above.
