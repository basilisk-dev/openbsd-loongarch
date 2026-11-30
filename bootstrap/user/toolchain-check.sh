#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
ulimit -d 786432
clang --version
ld.lld --version
test "$(clang -dumpmachine)" = loongarch64-unknown-openbsd8.0
# Static ABI configuration using the native linker's default section layout.
flags='-march=loongarch64 -mabi=lp64d -mno-lsx -mno-lasx -mno-relax -fno-emulated-tls -fno-pie'
link='-static -nopie --ld-path=/usr/bin/ld.lld'
clang $flags -O2 -fstack-protector-all -fno-builtin-sqrt -c /etc/sdk-check.c -o /tmp/sdk-check.o
clang $flags $link /tmp/sdk-check.o -lm -o /tmp/sdk-check
/tmp/sdk-check
printf 'NATIVE_C_OK: compiled, linked and executed in OpenBSD\n'
clang $flags -fPIE -static /etc/static-pie-check.c -o /tmp/static-pie-check
/tmp/static-pie-check
/tmp/static-pie-check
clang++ $flags -std=c++23 -O2 -c /etc/cxx-check.cpp -o /tmp/cxx-check.o
clang++ $flags $link /tmp/cxx-check.o -o /tmp/cxx-check
/tmp/cxx-check
printf 'NATIVE_CXX_OK: compiled, linked and executed in OpenBSD\n'
# Exercise the native archive tools and link through an archive index.
ar rc /tmp/libsdk-check.a /tmp/sdk-check.o
ranlib /tmp/libsdk-check.a
test "$(ar t /tmp/libsdk-check.a)" = sdk-check.o
clang $flags $link /tmp/libsdk-check.a -lm -o /tmp/archive-check
/tmp/archive-check
printf 'NATIVE_ARCHIVE_OK: archive creation, indexing, linking and execution\n'
# Build shared objects and a default-PIE executable with native Clang/LLD.
clang $flags -fPIC -ftls-model=initial-exec -shared /etc/dynamic-lib.c -Wl,-soname,libport.so.1.0 -o /usr/lib/libport.so.1.0
ln -s libport.so.1.0 /usr/lib/libport.so
clang $flags -fPIC -shared /etc/dynamic-late.c -Wl,-soname,liblate.so.1.0 -o /usr/lib/liblate.so.1.0
clang $flags -fPIE -DPIE_CHECK -rdynamic /etc/dynamic-check.c -lport -o /tmp/dynamic-check
/tmp/dynamic-check
/tmp/dynamic-check
clang $flags -fPIE -rdynamic /etc/relro-check.c -lport -o /tmp/relro-check
/tmp/relro-check
printf 'NATIVE_DYNAMIC_OK: native shared libraries, default PIE, dlopen and RELRO\n'
# Build unmodified release programs through the installed BSD make rules.
pwd_mkdb -p /etc/master.passwd
export MAKECONF=/etc/toolchain-mk.conf
test "$(make -C /usr/src/bin/echo -V COMPILER_VERSION)" = clang
mkdir -p /tmp/base-install/bin /tmp/base-install/usr/bin
for directory in bin/echo bin/pwd usr.bin/uname; do
    cd /usr/src/$directory
    make -j 2 all
    make -q "${directory##*/}"
    make DESTDIR=/tmp/base-install install
done
cd /
test "$(/tmp/base-install/bin/echo native-release-build)" = native-release-build
test "$(/tmp/base-install/bin/pwd)" = /
test "$(/tmp/base-install/usr/bin/uname -sm)" = 'OpenBSD loongarch64'
test "$(stat -f '%Lp:%u:%g' /tmp/base-install/bin/echo)" = 555:0:7
clang $flags $link /etc/elf-file-check.c -o /tmp/elf-file-check
/tmp/elf-file-check static /tmp/base-install/bin/echo
/tmp/elf-file-check static /tmp/base-install/bin/pwd
/tmp/elf-file-check dynamic /tmp/base-install/usr/bin/uname
printf 'NATIVE_BASE_BUILD_OK: release makefiles, compilation, stripped installation and execution\n'
printf 'int main( {\n' > /tmp/invalid.c
if clang $flags -c /tmp/invalid.c -o /tmp/invalid.o; then exit 1; fi
rm /tmp/libsdk-check.a /tmp/archive-check /tmp/sdk-check.o /tmp/sdk-check /tmp/cxx-check.o /tmp/cxx-check /tmp/invalid.c
sync
printf 'TOOLCHAIN_OK: native C/C++ compilation, runtime checks and invalid-input rejection\n'
