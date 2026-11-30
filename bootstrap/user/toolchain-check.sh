#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
ulimit -d 786432
clang --version
ld.lld --version
test "$(clang -dumpmachine)" = loongarch64-unknown-openbsd8.0
# Static bootstrap configuration, matching the cross SDK's tested ABI.
flags='-march=loongarch64 -mabi=lp64d -mno-lsx -mno-lasx -mno-relax -fno-emulated-tls -fno-pie'
link='-static -nopie --ld-path=/usr/bin/ld.lld -Wl,-T,/etc/static.ld'
clang $flags -O2 -fstack-protector-all -fno-builtin-sqrt -c /etc/sdk-check.c -o /tmp/sdk-check.o
clang $flags $link /tmp/sdk-check.o -lm -o /tmp/sdk-check
/tmp/sdk-check
printf 'NATIVE_C_OK: compiled, linked and executed in OpenBSD\n'
clang++ $flags -std=c++23 -O2 -c /etc/cxx-check.cpp -o /tmp/cxx-check.o
clang++ $flags $link /tmp/cxx-check.o -o /tmp/cxx-check
/tmp/cxx-check
printf 'NATIVE_CXX_OK: compiled, linked and executed in OpenBSD\n'
printf 'int main( {\n' > /tmp/invalid.c
if clang $flags -c /tmp/invalid.c -o /tmp/invalid.o; then exit 1; fi
rm /tmp/sdk-check.o /tmp/sdk-check /tmp/cxx-check.o /tmp/cxx-check /tmp/invalid.c
sync
printf 'TOOLCHAIN_OK: native C/C++ compilation, runtime checks and invalid-input rejection\n'
