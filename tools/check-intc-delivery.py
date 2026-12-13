#!/usr/bin/env python3
"""Run actual interrupt-controller code against a latched-message hardware model.

The model retains PIC message state until CLEAR, and does not turn a dropped
message into a level input at EIO. This catches a failure QEMU's level wiring
can hide. It is a regression model, not proof of physical-chip behavior.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root / 'port/sys/arch/loongarch64/loongarch64/intc.c').read_text()


def function(name):
    match = re.search(r'(?m)^(?:static )?[^\n]+\n' + name + r'\(', source)
    if not match:
        raise ValueError(name)
    start = source.index('{', match.start())
    depth = 1
    end = start + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[match.start():end] + '\n'


declarations = source[source.index('#define PIC_MASK'):source.index('static unsigned long\nintc_lock')]
init = function('intc_init')
# Only the CPU CSR assembly is replaced; all controller programming is actual C.
init = init.replace('__asm__ volatile("iocsrrd.d %0, %1" : "=r"(misc) : "r"(0x420UL));',
                    'misc = mock_misc;')
init = init.replace('__asm__ volatile("iocsrwr.d %0, %1" :: "r"(misc), "r"(0x420UL) : "memory");',
                    'mock_misc = misc;')
assert '__asm__' not in init

prelude = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
typedef unsigned long bus_space_handle_t;
typedef unsigned long bus_addr_t;
#define KASSERT assert
#define IPL_BIO 5
#define IPL_HIGH 15
#define IPL_SCHED 10
#define IPL_MPSAFE 0x100
#define IPL_IRQMASK 0xff
#define KERNEL_LOCK() ((void)0)
#define KERNEL_UNLOCK() ((void)0)
struct mutex { int unused; };
static void mtx_init(struct mutex *m, int level) { (void)m; (void)level; }
struct trapframe { int unused; };
static struct { unsigned ci_hwid, ci_idepth; } cpu;
#define curcpu() (&cpu)
static unsigned long intr_disable(void) { return 0; }
static void intr_restore(unsigned long state) { (void)state; }
static unsigned long intc_lock(void) { return 0; }
static void intc_unlock(unsigned long state) { (void)state; }
static int splraise(int level) { (void)level; return 0; }
static void splx(int level) { (void)level; }
#define panic(...) abort()
static int loongarch64_bs_tag;
static uint32_t iocsr[0x2000 / 4];
static unsigned char bridge[0x400];
static uint64_t line, latched;
static unsigned long mock_misc;
static unsigned calls, scenario;
static void bus_space_write_4(int *, bus_space_handle_t, unsigned, uint32_t);
static uint32_t bus_space_read_4(int *, bus_space_handle_t, unsigned);
'''
model = r'''
static uint32_t get32(unsigned off) { uint32_t v; memcpy(&v, bridge + off, 4); return v; }
static void set32(unsigned off, uint32_t v) { memcpy(bridge + off, &v, 4); }
static void message(unsigned irq) {
 if (iocsr[(eio + EIO_ENABLE) / 4 + irq / 32] & (1U << (irq % 32)))
  iocsr[(eio + EIO_COREISR) / 4 + irq / 32] |= 1U << (irq % 32);
}
static uint64_t pic_mask(void) { return get32(PIC_MASK) | ((uint64_t)get32(PIC_MASK + 4) << 32); }
static void bridge_send(void) {
 uint64_t message_enable = get32(PIC_HTMSI_ENABLE) |
  ((uint64_t)get32(PIC_HTMSI_ENABLE + 4) << 32);
 uint64_t send = line & ~pic_mask() & ~latched & message_enable;
 latched |= send;
 for (unsigned i = 0; i < 64; i++) if (send & (1ULL << i)) message(i);
}
static void level(unsigned irq, int high) {
 if (high) line |= 1ULL << irq; else line &= ~(1ULL << irq);
 bridge_send();
}
static void edge(unsigned irq) { level(irq, 1); level(irq, 0); }
static uint32_t io_read(unsigned long off) { return iocsr[off / 4]; }
static void io_write(unsigned long off, uint32_t v) {
 if (off >= eio + EIO_COREISR && off < eio + EIO_COREISR + 32)
  iocsr[off / 4] &= ~v;
 else iocsr[off / 4] = v;
}
static uint32_t bus_space_read_4(int *tag, bus_space_handle_t h, unsigned off) {
 (void)tag; (void)h; return get32(off);
}
static void bus_space_write_4(int *tag, bus_space_handle_t h, unsigned off, uint32_t v) {
 (void)tag; (void)h;
 if (off == PIC_CLEAR || off == PIC_CLEAR + 4)
  latched &= ~((uint64_t)v << ((off - PIC_CLEAR) * 8));
 else set32(off, v);
 if (off == PIC_MASK || off == PIC_MASK + 4 || off == PIC_CLEAR || off == PIC_CLEAR + 4)
  bridge_send();
}
static void bus_space_write_1(int *tag, bus_space_handle_t h, unsigned off, unsigned char v) {
 (void)tag; (void)h; bridge[off] = v;
}
static int bus_space_map(int *tag, unsigned long addr, unsigned len, int flags, bus_space_handle_t *h) {
 (void)tag; (void)len; (void)flags; *h = addr; return 0;
}
static void loongarch_cpu_intr_establish(unsigned input, int level,
 void (*fn)(void *, struct trapframe *), void *arg) {
 assert(input == 3 && level == IPL_BIO && fn != NULL && arg == NULL);
}
'''
actual = ''.join(function(n) for n in ('pic_read_bitmap', 'pic_write_bitmap',
                                      'handler_reserve', 'handler_acquire', 'handler_release',
                                      'update_enable', 'external_dispatch'))
actual += init + function('loongarch_intc_establish_gsi')
tests = r'''
static int callback(void *arg) {
 unsigned irq = (unsigned)(uintptr_t)arg;
 uint32_t bit = 1U << (irq % 32);
 calls++;
 assert(!(io_read(eio + EIO_COREISR + irq / 32 * 4) & bit));
 if (irq < wired_count) {
  assert(io_read(eio + EIO_ENABLE + irq / 32 * 4) & bit);
  if (!(wired_edges & (1ULL << irq))) {
   assert(pic_mask() & (1ULL << irq));
   if (scenario != 1) level(irq, 0);
  } else assert(!(pic_mask() & (1ULL << irq)));
 }
 if (scenario == 2) edge(irq);
 if (scenario == 3) message(irq);
 if (scenario == 4) { /* Another CPU changes a neighbour during this callback. */
  enabled[irq / 32] |= bit << 1; update_enable(irq / 32);
  assert(pic_mask() & (1ULL << irq));
 }
 if (scenario == 5) { /* Last handler is retired by another CPU. */
  enabled[irq / 32] &= ~bit; update_enable(irq / 32);
 }
 return 1;
}
static void reset(void) {
 memset(handlers, 0, sizeof(handlers)); memset(enabled, 0, sizeof(enabled));
 memset(wired_active, 0, sizeof(wired_active));
 memset(wired_unmasked, 0, sizeof(wired_unmasked));
 memset(iocsr, 0, sizeof(iocsr)); memset(bridge, 0xff, sizeof(bridge));
 line = latched = wired_edges = wired_polarity = 0;
 calls = scenario = initialized = mock_misc = 0;
 wired_count = msi_first = 64; gsi_base = 64;
 /* HT message mode resets disabled; initialization must enable both words. */
 set32(PIC_HTMSI_ENABLE, 0); set32(PIC_HTMSI_ENABLE + 4, 0);
 set32(4, 0x003f0001);
 intc_init(0x100000, 0x1400, 3, 1);
}
static void attach(unsigned irq, int isedge) {
 assert(loongarch_intc_establish_gsi(gsi_base + irq, isedge, 0,
  IPL_BIO, callback, (void *)(uintptr_t)irq) != NULL);
}
static void dispatch(void) { external_dispatch(NULL, NULL); }
int main(void) {
 reset();
 assert(pic_mask() == UINT64_MAX && latched == 0);
 assert(pic_read_bitmap(PIC_HTMSI_ENABLE) == UINT64_MAX);
 /* Distinct halves detect truncation, reversal and accidental duplication. */
 pic_write_bitmap(PIC_POLARITY, 0x8765432112345678ULL);
 assert(get32(PIC_POLARITY) == 0x12345678 && get32(PIC_POLARITY + 4) == 0x87654321);
 assert(pic_read_bitmap(PIC_POLARITY) == 0x8765432112345678ULL);
 pic_write_bitmap(PIC_POLARITY, 0);
 for (unsigned n = 0; n < 16; n++) {
  unsigned half = (io_read(eio + EIO_NODEMAP + n / 2 * 4) >> ((n % 2) * 16)) & 0xffff;
  assert(half == (1U << n));
 }
 for (unsigned n = 0; n < 64; n++) assert(bridge[PIC_ROUTE + n] == 1);
 assert(get32(PIC_AUTO0) == 0 && get32(PIC_AUTO0 + 4) == 0);
 assert(get32(PIC_AUTO1) == 0 && get32(PIC_AUTO1 + 4) == 0);
 /* Upper-bank level source must work repeatedly, not only its first message. */
 attach(48, 0);
 for (unsigned n = 1; n <= 3; n++) {
  level(48, 1); dispatch(); assert(calls == n && latched == 0);
 }
 /* An asserted source is replayed after service, without disabling EIO. */
 scenario = 1; level(48, 1); dispatch(); assert(calls == 4);
 assert(io_read(eio + EIO_COREISR + 4) & (1U << 16));
 scenario = 0; dispatch(); assert(calls == 5 && latched == 0);
 /* Attaching a shared handler must preserve a queued neighbouring event. */
 level(48, 1); uint64_t saved = latched; attach(49, 0); attach(48, 0);
 assert(latched == saved);
 dispatch(); assert(calls == 7);
 reset(); attach(48, 0); scenario = 4; level(48, 1); dispatch();
 assert(calls == 1 && !(pic_mask() & (1ULL << 48)));
 reset(); attach(48, 0); scenario = 5; level(48, 1); dispatch();
 assert(calls == 1 && (pic_mask() & (1ULL << 48)));
 assert(!(io_read(eio + EIO_ENABLE + 4) & (1U << 16)));
 /* Edges arriving during a callback must survive its return. */
 reset(); attach(63, 1); scenario = 2; edge(63); dispatch();
 assert(calls == 1 && (io_read(eio + EIO_COREISR + 4) & (1U << 31)));
 scenario = 0; dispatch(); assert(calls == 2);
 /* MSI uses only EIO; a second message must also survive the callback. */
 reset(); handlers[130][0] = (struct external_handler){ .func = callback,
  .arg = (void *)(uintptr_t)130, .irq = 130, .level = IPL_BIO };
 enabled[4] = 4; update_enable(4); scenario = 3; message(130); dispatch();
 assert(calls == 1 && io_read(eio + EIO_COREISR + 16) == 4 && pic_mask() == UINT64_MAX);
 scenario = 0; dispatch(); assert(calls == 2);
 /* Mode changes across the bank boundary must preserve other sources. */
 reset(); attach(31, 1); attach(32, 1); attach(63, 1);
 assert(pic_read_bitmap(PIC_EDGE) == ((1ULL << 31) | (1ULL << 32) | (1ULL << 63)));
 assert(loongarch_intc_establish_gsi(gsi_base + 30, 0, 1,
  IPL_BIO, callback, (void *)(uintptr_t)30) != NULL);
 assert(loongarch_intc_establish_gsi(gsi_base + 62, 0, 1,
  IPL_BIO, callback, (void *)(uintptr_t)62) != NULL);
 assert(pic_read_bitmap(PIC_POLARITY) == ((1ULL << 30) | (1ULL << 62)));
 edge(31); edge(32); edge(63); dispatch(); assert(calls == 3);
 /* Partial final wired bank must not expose nonexistent PIC sources. */
 reset(); wired_count = 33; enabled[1] = 0xffffffff; update_enable(1);
 assert(get32(PIC_MASK + 4) == 0xfffffffe);
 puts("INTC_DELIVERY_OK: 32-bit register pairs, routing reset, repeated levels, replay, shared/retiring handlers, edges and MSI");
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='intc-delivery-') as tmp:
    tmp = Path(tmp)
    (tmp / 'test.c').write_text(prelude + declarations + model + actual + tests)
    subprocess.run([os.environ.get('CC', 'cc'), '-DMULTIPROCESSOR', '-O2',
                    '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                    '-Wno-unused-variable', str(tmp / 'test.c'), '-o', str(tmp / 'test')], check=True)
    subprocess.run([str(tmp / 'test')], check=True)
