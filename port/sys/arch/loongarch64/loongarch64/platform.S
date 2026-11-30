/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <loongarchreg.h>

/* QEMU virt GED: event base 0x100e0000, 4-byte event selector,
 * 24-byte memory hotplug region, then sleep/status/reset byte registers.
 * See QEMU v11.0.1 include/hw/{loongarch/virt,acpi/generic_event_device}.h.
 * These terminal operations require mapped mode, as does the running kernel.
 */
.text
.globl loongarch_virt_reset
.type loongarch_virt_reset,@function
loongarch_virt_reset:
    li.d $t1, 0x80000000100e001e
    ori $t2, $zero, 0x42
    b 1f
.size loongarch_virt_reset, .-loongarch_virt_reset

.globl loongarch_virt_powerdown
.type loongarch_virt_powerdown,@function
loongarch_virt_powerdown:
    li.d $t1, 0x80000000100e001c
    ori $t2, $zero, 0x34 /* SLP_EN | (S5 << 2) */
1:
    ori $t0, $zero, LA_CRMD_IE
    csrxchg $zero, $t0, LA_CSR_CRMD
    li.d $t0, 0x8000000000000001 /* PLV0, strongly ordered uncached */
    csrwr $t0, LA_CSR_DMW2
    ibar 0
    dbar 0
    st.b $t2, $t1, 0
    dbar 0
    ret /* Allows the caller to report a failed platform operation. */
.size loongarch_virt_powerdown, .-loongarch_virt_powerdown
