#!/bin/sh
# Stage release files without mixing in the bootstrap root's extra tools.
set -eu
kernel_config=${1:-GENERIC.MP}
case $kernel_config in
GENERIC|GENERIC.MP) ;;
*) echo "Unknown release kernel configuration: $kernel_config" >&2; exit 1 ;;
esac
export PATH=/bin:/sbin:/usr/bin:/usr/sbin MAKECONF=/etc/world-mk.conf
ulimit -d 6291456
trap 'status=$?; sync; if test "$status" -ne 0; then echo RELEASE_STAGE_FAILED: status $status; /sbin/halt -p; fi' EXIT
mtree -qdef /usr/src/etc/mtree/4.4BSD.dist -p / -U
for tool in gpioctl pcidump; do
    cd /usr/src/usr.sbin/$tool
    make obj
    make all
    make install
done
printf 'RELEASE_EXTRA_TOOLS_OK: native gpioctl and pcidump built and installed\n'
# Repair configuration-file selection now that the architecture lists exist.
/bin/sh /usr/src/distrib/sets/makeetcset /usr/src make
printf 'RELEASE_ETC_SELECTION_OK: configuration selection completed\n'
export DESTDIR=/release-dest
test ! -e "$DESTDIR"
mkdir -m 700 "$DESTDIR"
df -h /
cd /usr/src/etc
make distribution
printf 'RELEASE_DISTRIBUTION_OK: base installed into separate destination\n'
# Build using the installed native compiler, then exercise the source-independent
# relink archive before adding it to the release destination.
(
    unset DESTDIR
    kernel_obj=/usr/obj/release-kernel/$kernel_config
    mkdir -p "$kernel_obj"
    # config rewrites Makefile even when unchanged; all kernel objects depend on it.
    # Preserve timestamps only for byte-identical generated regular files, so actual
    # configuration/header changes still invalidate their dependent objects.
    config_previous=$(mktemp -d /tmp/kernel-config.XXXXXXXX)
    for generated in "$kernel_obj/Makefile" "$kernel_obj/ioconf.c" "$kernel_obj/"*.h; do
        if test -f "$generated" && test ! -L "$generated"; then
            cp -p "$generated" "$config_previous/"
        fi
    done
    config -s /usr/src/sys -b "$kernel_obj" /usr/src/sys/arch/loongarch64/conf/"$kernel_config"
    for previous in "$config_previous/"*; do
        test -f "$previous" || continue
        generated="$kernel_obj/${previous##*/}"
        if test -f "$generated" && test ! -L "$generated" && cmp -s "$previous" "$generated"; then
            touch -r "$previous" "$generated"
        fi
    done
    rm -rf "$config_previous"
    cd "$kernel_obj"
    make -j 2 bsd
    make -q bsd
    cp bsd /bsd.release.initial
    cd /usr/obj/release-kernel
    tar -czf /kernel-release.tgz \
        "$kernel_config/Makefile" "$kernel_config/ld.script" \
        "$kernel_config/makegap.sh" "$kernel_config/"*.o
    mkdir -p /usr/obj/release-relink
    cd /usr/obj/release-relink
    tar -xzf /kernel-release.tgz
    cd "$kernel_config"
    make newbsd
    test -s bsd
    if cmp -s bsd /bsd.release.initial; then
        echo 'RELEASE_RELINK_FAILED: kernel did not change'
        exit 1
    fi
    nm bsd > kernel-symbols
    grep ' kernel_entry_pa$' kernel-symbols
    grep ' main$' kernel-symbols
    cp bsd /bsd.release
)
install -m 644 /kernel-release.tgz "$DESTDIR/usr/share/relink/kernel.tgz"
printf 'RELEASE_KERNEL_RELINK_OK: native %s built and relinked from archive\n' "$kernel_config"
cd /usr/src/distrib/sets
/bin/sh checkflist > /release-file-diff 2>&1 || {
    cat /release-file-diff
    exit 1
}
printf 'RELEASE_STAGE_OK: staged files match release manifests\n'
sync
