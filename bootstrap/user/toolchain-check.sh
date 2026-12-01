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
flags='-march=loongarch64 -mabi=lp64d -mno-lsx -mno-lasx -mno-relax -fno-pie'
link='-static -nopie --ld-path=/usr/bin/ld.lld'
clang $flags -fPIE -O2 -fstack-protector-all -fno-builtin-sqrt -c /etc/sdk-check.c -o /tmp/sdk-check.o
clang $flags $link /tmp/sdk-check.o -lm -o /tmp/sdk-check
/tmp/sdk-check
printf 'NATIVE_C_OK: compiled, linked and executed in OpenBSD\n'
clang $flags -fPIE -static /etc/static-pie-check.c -o /tmp/static-pie-check
/tmp/static-pie-check
/tmp/static-pie-check
clang++ $flags -fPIE -std=c++23 -O2 -c /etc/cxx-check.cpp -o /tmp/cxx-check.o
clang++ $flags $link /tmp/cxx-check.o -o /tmp/cxx-check
/tmp/cxx-check
printf 'NATIVE_CXX_OK: compiled, linked and executed in OpenBSD\n'
clang $flags -fPIE -static /tmp/sdk-check.o -lm -o /tmp/sdk-pie-check
/tmp/sdk-pie-check
clang++ $flags -fPIE -static /tmp/cxx-check.o -o /tmp/cxx-pie-check
/tmp/cxx-pie-check
printf 'NATIVE_PIE_LIBRARIES_OK: static PIE C/libm and C++/pthread runtimes\n'
# Exercise the default native C++ driver with installed shared runtimes.
clang++ -std=c++23 -O2 -pthread -DSHARED_CXX_CHECK /etc/cxx-check.cpp -o /tmp/cxx-shared-check
/tmp/cxx-shared-check
printf 'NATIVE_SHARED_CXX_OK: default native C++ driver and shared runtimes\n'
# Exercise the native archive tools and link through an archive index.
ar rc /tmp/libsdk-check.a /tmp/sdk-check.o
ranlib /tmp/libsdk-check.a
test "$(ar t /tmp/libsdk-check.a)" = sdk-check.o
clang $flags $link /tmp/libsdk-check.a -lm -o /tmp/archive-check
/tmp/archive-check
printf 'NATIVE_ARCHIVE_OK: archive creation, indexing, linking and execution\n'
# Build shared objects and a default-PIE executable with native Clang/LLD.
clang $flags -fPIC -shared /etc/dynamic-lib.c -Wl,-soname,libport.so.1.0 -o /usr/lib/libport.so.1.0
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
for directory in bin/echo bin/pwd usr.bin/uname bin/ksh bin/ls bin/pax; do
    cd /usr/src/$directory
    make -j 2 all
    make -q "${directory##*/}"
    make DESTDIR=/tmp/base-install install
done
cd /
set -x
test "$(/tmp/base-install/bin/echo native-release-build)" = native-release-build
test "$(/tmp/base-install/bin/pwd)" = /
test "$(/tmp/base-install/usr/bin/uname -sm)" = 'OpenBSD loongarch64'
test "$(stat -f '%Lp:%u:%g' /tmp/base-install/bin/echo)" = 555:0:7
/tmp/base-install/bin/ksh /etc/shell-check.sh
mkdir /tmp/archive-source /tmp/archive-result
printf 'native archive content\n' > /tmp/archive-source/payload
(cd /tmp/archive-source && /tmp/base-install/bin/pax -w -f /tmp/base.pax payload)
(cd /tmp/archive-result && /tmp/base-install/bin/pax -r -f /tmp/base.pax)
cmp /tmp/archive-source/payload /tmp/archive-result/payload
test "$(/tmp/base-install/bin/ls /tmp/archive-result)" = payload

clang $flags $link /etc/elf-file-check.c -o /tmp/elf-file-check
/tmp/elf-file-check static /tmp/base-install/bin/echo
/tmp/elf-file-check static /tmp/base-install/bin/pwd
/tmp/elf-file-check dynamic /tmp/base-install/usr/bin/uname
for path in /tmp/sdk-pie-check /tmp/cxx-pie-check /tmp/base-install/bin/ksh /tmp/base-install/bin/ls /tmp/base-install/bin/pax; do
    /tmp/elf-file-check static "$path"
done
set +x
printf 'NATIVE_BASE_BUILD_OK: release makefiles, compilation, stripped installation and execution\n'
printf 'int main( {\n' > /tmp/invalid.c
if clang $flags -c /tmp/invalid.c -o /tmp/invalid.o; then exit 1; fi
rm /tmp/libsdk-check.a /tmp/archive-check /tmp/sdk-check.o /tmp/sdk-check /tmp/cxx-check.o /tmp/cxx-check /tmp/invalid.c
sync
printf 'TOOLCHAIN_OK: native C/C++ compilation, runtime checks and invalid-input rejection\n'
