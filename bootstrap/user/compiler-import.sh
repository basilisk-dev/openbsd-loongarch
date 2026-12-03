#!/bin/sh
# Import into a disposable copy of a completed native world checkpoint.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin MAKECONF=/etc/world-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then echo COMPILER_IMPORT_FAILED: $status; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
work=$(mktemp -d /var/tmp/compiler-import.XXXXXXXX)
# Check and retain the native utilities needed before make build reaches them.
for tool in perl m4 lex makeinfo install-info; do
    test -x "/usr/bin/$tool"
    sha256 "/usr/bin/$tool" >> "$work/prerequisites.sha256"
done
/usr/bin/perl -MConfig -e 'die unless $^O eq "openbsd" && $Config{archname} =~ /^loongarch64-openbsd/ && $Config{ivsize} == 8;'
# These fixed commands are generated only after host archive/member validation.
/bin/sh /mnt/verify-payload.sh
set -- $(cat /mnt/artifact-paths)
(cd / && tar -cpf "$work/previous-runtime.tar" "$@")
for name do
    mode=555
    case "$name" in *.a|*.so.*) mode=444 ;; esac
    install -F -o root -g bin -m "$mode" "/mnt/root/$name" "/$name"
    cmp "/mnt/root/$name" "/$name"
done
for alias in clang++ clang-cpp cc c++ cpp; do
    ln -f /usr/bin/clang "/usr/bin/$alias"
    cmp /usr/bin/clang "/usr/bin/$alias"
done
ln -f /usr/bin/ld.lld /usr/bin/ld
cmp /usr/bin/ld.lld /usr/bin/ld
/sbin/ldconfig
/bin/sh /mnt/clang-resource-install.sh
/usr/bin/cc --version
/usr/bin/ld --version
/usr/bin/cc -dumpmachine | grep '^loongarch64-.*openbsd'
/bin/sh /mnt/compiler-runtime-check.sh /usr/bin/cc /usr/bin/ld
for optimization in 0 2; do
    for linkage in dynamic static; do
        flag=
        test "$linkage" != static || flag=-static
        /usr/bin/cc -O"$optimization" $flag /mnt/rounding-builtin-check.c -o "$work/rounding"
        "$work/rounding"
    done
done
sha256 -c "$work/prerequisites.sha256"
/usr/bin/perl -MConfig -e 'die unless $^O eq "openbsd" && $Config{archname} =~ /^loongarch64-openbsd/;'
printf 'COMPILER_IMPORT_OK: imported compiler/runtime qualified; native world prerequisites retained\n'
sync
/sbin/halt -p
