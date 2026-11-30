/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include "loongarchreg.h"
typedef unsigned long u64;
volatile u64 probe_timer_count;
volatile u64 probe_syscall_count;
extern void loongarch_exception(void);
extern int probe_libkern(void);
extern int probe_context(void);
extern void probe_user(void);
extern int probe_trap_registers(void);
extern int probe_atomics(void);
extern int probe_process_regs(void);
extern int probe_copy(void);
extern int probe_mmu(void);
extern volatile u64 probe_user_count, probe_priv_count, probe_nested_count;
extern volatile u64 probe_trap_failed, probe_user_returns;
#define csr_write(reg, value) do { \
    u64 v = (u64)(value); \
    __asm__ volatile("csrwr %0, %1" : "+r"(v) : "i"(reg) : "memory"); \
} while (0)
static volatile unsigned char *const uart = (void *)0x1fe001e0UL;
static volatile u64 bss_probe;
static void putc(int c)
{
    while ((uart[5] & 0x20) == 0)
        ;
    uart[0] = c;
}
static void puts(const char *s)
{
    while (*s) {
        if (*s == '\n')
            putc('\r');
        putc(*s++);
    }
}
/* Test-only panic sink: a kernel invariant failure must fail the harness. */
__attribute__((noreturn)) void panic(const char *fmt, ...)
{
    puts("FAIL: panic: ");
    puts(fmt);
    puts("\n");
    for (;;)
        __asm__ volatile("idle 0");
}
void probe_main(void)
{
    puts("LoongArch OpenBSD port: freestanding boot probe\n");
    if (bss_probe != 0) {
        puts("FAIL: BSS\n");
        return;
    }
    bss_probe = 0x12345678UL;
    if (bss_probe == 0x12345678UL)
        puts("PASS: ELF entry, stack, C, BSS, RAM, polling UART\n");
    csr_write(LA_CSR_ECFG, 0);
    csr_write(LA_CSR_KSAVE0, 0);
    csr_write(LA_CSR_KSAVE1, 0);
    csr_write(LA_CSR_EENTRY, loongarch_exception);
    __asm__ volatile("syscall 0" ::: "memory");
    if (probe_syscall_count != 1 || probe_nested_count != 1 || probe_trap_failed) {
        puts("FAIL: synchronous exception\n");
        return;
    }
    puts("PASS: synchronous exception and ertn\n");
    csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
    csr_write(LA_CSR_ECFG, LA_ESTAT_TIMER);
    csr_write(LA_CSR_TCFG, 4000000 | LA_TCFG_EN);
    u64 ie = LA_CRMD_IE;
    __asm__ volatile("csrxchg %0, %1, %2" : "+r"(ie)
        : "r"((u64)LA_CRMD_IE), "i"(LA_CSR_CRMD) : "memory");
    while (probe_timer_count == 0)
        __asm__ volatile("nop" ::: "memory");
    ie = 0;
    __asm__ volatile("csrxchg %0, %1, %2" : "+r"(ie)
        : "r"((u64)LA_CRMD_IE), "i"(LA_CSR_CRMD) : "memory");
    csr_write(LA_CSR_TCFG, 0);
    csr_write(LA_CSR_ECFG, 0);
    puts("PASS: timer interrupt and return\n");
    if (!probe_libkern()) {
        puts("FAIL: OpenBSD libkern\n");
        return;
    }
    puts("PASS: OpenBSD libkern and machine types\n");
    if (!probe_context()) {
        puts("FAIL: kernel saved context\n");
        return;
    }
    puts("PASS: kernel setjmp/longjmp saved registers and stack\n");
    if (!probe_trap_registers() || probe_trap_failed ||
        probe_syscall_count != 2 || probe_nested_count != 2) {
        puts("FAIL: full integer trap frame\n");
        return;
    }
    puts("PASS: full integer trap frame and nested exceptions\n");
    probe_user();
    if (probe_user_count != 2 || probe_priv_count != 1 ||
        probe_user_returns != 2 || probe_trap_failed) {
        puts("FAIL: user exception and kernel stack transition\n");
        return;
    }
    puts("PASS: PLV3 traps, kernel stack switch, privilege rejection, return\n");
    if (!probe_atomics()) {
        puts("FAIL: kernel atomics\n");
        return;
    }
    puts("PASS: OpenBSD word, doubleword, pointer atomics and barriers\n");
    if (!probe_process_regs()) {
        puts("FAIL: process register access\n");
        return;
    }
    puts("PASS: process registers, PC validation, privileged state preservation\n");
    if (!probe_copy()) {
        puts("FAIL: kernel copy routines\n");
        return;
    }
    puts("PASS: copy routines, bounds, strings, hardware fault recovery\n");
    if (!probe_mmu()) {
        puts("FAIL: TLB refill and address translation\n");
        return;
    }
    puts("PASS: four-level TLB refill, ASIDs, invalidation, R/W/X permissions, UVM page copy/zero, pmap bootstrap/lookup/mutations/growth, PLV3 address-space switch and code synchronization, scalar/LSX/LASX contexts, process stack switch, fork/exec/signal context, syscall results, IPL/soft interrupts, CPU IRQ dispatch and idle wakeup, PCH/EIO UART interrupts, timer deadlines, table reclamation, pmap reference/modify faults and protection, bus space and UART MMIO, DMA bounce synchronization, Internet checksums\n");
    puts("This probe is not an OpenBSD kernel.\n");
}
