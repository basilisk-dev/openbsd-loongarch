#!/usr/bin/env python3
"""Exercise the real EFI kernel selection policy with mocked filesystem reads."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'port/sys/arch/loongarch64/stand/efiboot/loader.c').read_text()
start = source.index('static EFI_STATUS\nread_boot_kernel(')
end = source.index('\n/* EFI load options', start)
preamble = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <wchar.h>
typedef void VOID;
typedef void *EFI_HANDLE;
typedef size_t UINTN;
typedef uint8_t UINT8;
typedef int EFI_STATUS;
#define EFI_SUCCESS 0
#define EFI_NOT_FOUND 1
#define EFI_DEVICE_ERROR 2
#define EFI_LOAD_ERROR 3
#define EFI_OUT_OF_RESOURCES 4
#define EFI_ERROR(x) ((x) != 0)
static int results[3], calls, expected[3];
struct output { void (*OutputString)(struct output *, const wchar_t *); };
static void output(struct output *out, const wchar_t *s) { (void)out; (void)s; }
static struct output con = { output };
static struct { struct output *ConOut; } table = { &con }, *st = &table;
static EFI_STATUS read_source(int which, VOID **buffer, UINTN *size) {
    assert(calls < 3 && expected[calls++] == which);
    if (results[which] == EFI_SUCCESS) { *buffer = &results[which]; *size = 64; }
    return results[which];
}
static EFI_STATUS efi_read_ffs_kernel(void *system, EFI_HANDLE image,
    VOID **buffer, UINTN *size, UINT8 *duid, int preferred_only) {
    (void)image; (void)duid; assert(system == st);
    return read_source(preferred_only ? 0 : 2, buffer, size);
}
static EFI_STATUS read_kernel(EFI_HANDLE image, VOID **buffer, UINTN *size) {
    (void)image; return read_source(1, buffer, size);
}
'''
tests = r'''
static void check(int a, int b, int c, int count, int status, int source) {
    VOID *buffer = NULL; UINTN size = 0; UINT8 duid[8] = {0};
    results[0] = a; results[1] = b; results[2] = c;
    expected[0] = 0; expected[1] = 1; expected[2] = 2; calls = 0;
    assert(read_boot_kernel(NULL, &buffer, &size, duid) == status);
    assert(calls == count);
    if (status == EFI_SUCCESS) assert(buffer == &results[source] && size == 64);
}
int main(void) {
    /* Same-disk FFS first, USB ESP before unrelated FFS, separate-ESP fallback. */
    check(0, 0, 0, 1, 0, 0);
    check(1, 0, 0, 2, 0, 1);
    check(1, 1, 0, 3, 0, 2);
    check(1, 1, 1, 3, 1, -1);
    /* An actual read/format/allocation error must not boot a different OS. */
    for (int error = EFI_DEVICE_ERROR; error <= EFI_OUT_OF_RESOURCES; error++) {
        check(error, 0, 0, 1, error, -1);
        check(1, error, 0, 2, error, -1);
        check(1, 1, error, 3, error, -1);
    }
    puts("PASS: selected-disk FFS, own ESP, other-disk fallback and error propagation");
}
'''
with tempfile.TemporaryDirectory(prefix='efi-boot-selection-') as directory:
    tmp = Path(directory)
    src, binary = tmp/'check.c', tmp/'check'
    src.write_text(preamble + source[start:end] + tests)
    subprocess.run(['cc', '-O2', '-Wall', '-Wextra', '-Werror', str(src), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
