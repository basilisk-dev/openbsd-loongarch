#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/kernel-mk.conf
kernel_config=${1:-BRINGUP}
case $kernel_config in
BRINGUP) kernel_obj=/usr/obj/kernel-native; kernel_output=/bsd.native ;;
GENERIC|GENERIC.MP|DRIVERS|DRIVERS.GPU|SERVICES|DEBUGGER)
    kernel_obj=/usr/obj/release-kernel/$kernel_config
    kernel_suffix=$(echo "$kernel_config" | tr 'A-Z' 'a-z')
    kernel_output=/bsd.$kernel_suffix.native ;;
RAMDISK|RAMDISK.DIAG)
    kernel_obj=/usr/obj/kernel-$kernel_config
    kernel_suffix=$(echo "$kernel_config" | tr 'A-Z' 'a-z')
    kernel_output=/bsd.$kernel_suffix.native ;;
*) echo "Unknown kernel configuration: $kernel_config" >&2; exit 1 ;;
esac
kernel_build_config=$kernel_config
config_profile=
if test "${2:-}" = --profile; then
    case $kernel_config in
    GENERIC|GENERIC.MP) ;;
    *) echo "Profiling build requires GENERIC or GENERIC.MP" >&2; exit 1 ;;
    esac
    config_profile=-p
    kernel_build_config=$kernel_config.PROF
    kernel_obj=$kernel_obj.PROF
    kernel_suffix=$kernel_suffix.prof
    kernel_output=/bsd.$kernel_suffix.native
elif test -n "${2:-}"; then
    echo "Unknown kernel build option: $2" >&2; exit 1
fi
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "NATIVE_KERNEL_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
pwd_mkdb -p /etc/master.passwd
mkdir -p /var/run "$kernel_obj"
dev_mkdb
for name in yacc tsort awk nm mktemp; do
    cd /usr/src/usr.bin/$name
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
# config rewrites Makefile even when unchanged; all kernel objects depend on it.
# Preserve timestamps only for byte-identical generated regular files, so actual
# configuration/header changes still invalidate their dependent objects.
config_previous=$(mktemp -d /tmp/kernel-config.XXXXXXXX)
for generated in "$kernel_obj/Makefile" "$kernel_obj/ioconf.c" "$kernel_obj/"*.h; do
    if test -f "$generated" && test ! -L "$generated"; then
        cp -p "$generated" "$config_previous/"
    fi
done
config $config_profile -s /usr/src/sys -b "$kernel_obj" /usr/src/sys/arch/loongarch64/conf/"$kernel_config"
for previous in "$config_previous/"*; do
    test -f "$previous" || continue
    generated="$kernel_obj/${previous##*/}"
    if test -f "$generated" && test ! -L "$generated" && cmp -s "$previous" "$generated"; then
        touch -r "$previous" "$generated"
    fi
done
rm -rf "$config_previous"
cd "$kernel_obj"
# Retained images may have generated files newer than copied source timestamps.
# Compare content so an old linker script cannot silently omit ELF metadata.
if ! cmp -s /usr/src/sys/arch/loongarch64/conf/kern.ldscript ld.script; then
    rm -f ld.script bsd
fi
make -j 2 bsd
make -q bsd
nm bsd > kernel-symbols
grep ' kernel_entry_pa$' kernel-symbols
grep ' main$' kernel-symbols
test -s bsd
if test "$kernel_config" = RAMDISK || test "$kernel_config" = RAMDISK.DIAG; then
    grep ' rd_root_image$' kernel-symbols
    grep ' rd_root_size$' kernel-symbols
fi
if test "$kernel_config" = DEBUGGER; then
    for symbol in ddb_init kdb_trap db_mp_enter db_stack_trace_print loongarch_ddb_entry; do
        grep " $symbol\$" kernel-symbols
    done
fi
cp bsd "$kernel_output"
case $kernel_config in
GENERIC|GENERIC.MP|DRIVERS|DRIVERS.GPU|SERVICES|DEBUGGER)
    # Keep the installed kernel and its future randomized relinks in sync.
    cd /usr/obj/release-kernel
    tar -czf /kernel.$kernel_suffix.tgz "$kernel_build_config/Makefile" "$kernel_build_config/ld.script" \
        "$kernel_build_config/makegap.sh" "$kernel_build_config/"*.o
    test -s /kernel.$kernel_suffix.tgz ;;
esac
printf 'NATIVE_KERNEL_CONFIG_OK: %s\n' "$kernel_build_config"
sync
printf 'NATIVE_KERNEL_BUILD_OK: release config, native compiler and BSD make linked %s\n' "$kernel_output"
