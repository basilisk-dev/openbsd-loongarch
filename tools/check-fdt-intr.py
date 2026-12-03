#!/usr/bin/env python3
"""Exercise the actual FDT interrupt dispatcher with mock firmware/controllers."""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/arch/loongarch64/loongarch64/fdt_intr.c').read_text()
source = re.sub(r'^#include .*\n', '', source, flags=re.M)
header = (root/'port/sys/arch/loongarch64/include/intr.h').read_text()
start = header.index('struct cpu_info;\nstruct interrupt_controller')
end = header.index('\nstruct trapframe;', start)
declarations = header[start:end]
prelude = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <sys/queue.h>
#define KASSERT assert
#define M_TEMP 1
#define M_DEVBUF 2
#define M_WAITOK 0
static int allocations, established, removed, fail_establish;
static int extended, bytes, short_read, inherited;
static uint32_t properties[12];
static int controller_cookie, interrupt_cookie;
static int expected_line;
static void *checked_alloc(size_t n) {
    void *p = malloc(n); assert(p); allocations++; return p;
}
static void checked_free(void *p) { assert(p); allocations--; free(p); }
#define malloc(n,t,f) checked_alloc(n)
#define free(p,t,n) checked_free(p)
static uint32_t OF_getpropint(int node, const char *key, uint32_t def) {
    if (node == 10 && !strcmp(key, "#interrupt-cells")) return 2;
    if (node == 10 && !strcmp(key, "phandle")) return 42;
    if (node == 20 && !inherited && !strcmp(key, "interrupt-parent")) return 42;
    return def;
}
static int OF_getnodebyphandle(uint32_t ph) { return ph == 42 ? 10 : 0; }
static int OF_parent(int node) { return node == 20 && inherited ? 10 : 0; }
static int OF_getpropbool(int node, const char *key) {
    return node == 10 && !strcmp(key, "interrupt-controller");
}
static int OF_getproplen(int node, const char *key) {
    assert(node == 20);
    return !strcmp(key, extended ? "interrupts-extended" : "interrupts") ? bytes : -1;
}
static int OF_getpropintarray(int node, const char *key, void *out, int len) {
    assert(node == 20); (void)key;
    memcpy(out, properties, len);
    return short_read ? len - 4 : len;
}
'''
tests = r'''
static int handler(void *arg) { return arg == &controller_cookie; }
static void *establish(void *cookie, int *cells, int level, struct cpu_info *ci,
    int (*func)(void *), void *arg, char *name) {
    assert(cookie == &controller_cookie);
    assert(cells[0] == expected_line && cells[1] == 4);
    assert(level == 6 && ci == NULL && func == handler);
    assert(arg == &controller_cookie && !strcmp(name, "test"));
    established++;
    return fail_establish ? NULL : &interrupt_cookie;
}
static void remove_interrupt(void *cookie) {
    assert(cookie == &interrupt_cookie); removed++;
}
static int enabled, disabled;
static void enable_interrupt(void *cookie) {
    assert(cookie == &interrupt_cookie); enabled++;
}
static void disable_interrupt(void *cookie) {
    assert(cookie == &interrupt_cookie); disabled++;
}
static void *request(int idx) {
    return loongarch_intr_establish_fdt_idx(20, idx, 6, handler,
        &controller_cookie, "test");
}
int main(void) {
    struct interrupt_controller controller = {
        .ic_node = 10, .ic_cookie = &controller_cookie,
        .ic_establish = establish, .ic_disestablish = remove_interrupt,
        .ic_enable = enable_interrupt, .ic_disable = disable_interrupt
    };
    void *cookie;
    bytes = 8; properties[0] = 7; properties[1] = 4; expected_line = 7;
    assert(request(0) == NULL); /* no registered controller */
    loongarch_intr_register_fdt(&controller);
    assert(request(-1) == NULL);
    cookie = request(0); assert(cookie && cookie != &interrupt_cookie);
    assert(allocations == 1 && established == 1 && removed == 0);
    loongarch_intr_disable_fdt(cookie);
    loongarch_intr_enable_fdt(cookie);
    assert(disabled == 1 && enabled == 1);
    loongarch_intr_disestablish_fdt(cookie);
    assert(allocations == 0 && removed == 1);
    inherited = 1;
    cookie = request(0); assert(cookie); loongarch_intr_disestablish_fdt(cookie);
    inherited = 0;
    assert(request(1) == NULL); /* absent index */
    bytes = 4; assert(request(0) == NULL); /* truncated interrupt tuple */
    bytes = 3; assert(request(0) == NULL); /* non-cell property size */
    bytes = 8; short_read = 1; assert(request(0) == NULL); short_read = 0;
    fail_establish = 1; assert(request(0) == NULL); fail_establish = 0;
    assert(allocations == 0 && removed == 2);
    extended = 1; bytes = 24;
    properties[0] = 42; properties[1] = 8; properties[2] = 4;
    properties[3] = 42; properties[4] = 9; properties[5] = 4;
    expected_line = 9;
    cookie = request(1); assert(cookie); loongarch_intr_disestablish_fdt(cookie);
    properties[0] = 99; assert(request(0) == NULL); /* unknown controller */
    properties[0] = 42; bytes = 8; assert(request(0) == NULL); /* short tuple */
    properties[0] = 0; properties[1] = 42; properties[2] = 9;
    properties[3] = 4; bytes = 16;
    assert(request(0) == NULL); /* empty extended entry */
    cookie = request(1); assert(cookie); loongarch_intr_disestablish_fdt(cookie);
    assert(allocations == 0 && removed == 4 && established == 5);
    puts("FDT_INTR_OK: parent lookup, tuple bounds, failed establishment, masking, owned teardown");
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='loong-fdt-intr-') as directory:
    path = Path(directory)
    (path/'test.c').write_text(prelude + declarations + source + tests)
    subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra',
                    '-Werror', '-Wno-sign-compare', '-Wno-pointer-sign', str(path/'test.c'),
                    '-o', str(path/'test')], check=True)
    subprocess.run([str(path/'test')], check=True)
