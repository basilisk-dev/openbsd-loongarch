#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
work=$(mktemp -d /tmp/xenocara-libs.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cat > "$work/list.mk" <<'MAKE_END'
.include "/usr/xenocara/lib/Makefile"
loong-library-list:
	@echo ${SUBDIR}
MAKE_END
cd /usr/xenocara/lib
libraries=$(make -f "$work/list.mk" loong-library-list)
# An interrupted run can resume at a named library after its prerequisites
# have been installed. Validate the requested suffix before building anything.
start=${XENOCARA_LIBRARY_START:-}
case ${XENOCARA_MESA_INCREMENTAL:-no} in
yes) test "$start" = mesa ;;
no) ;;
*) echo 'XENOCARA_MESA_INCREMENTAL must be yes or no' >&2; exit 1 ;;
esac
if test -n "$start"; then
    found=no
    after_xlib=no
    for directory in $libraries; do
        if test "$after_xlib" = yes && test "$directory" = "$start"; then
            found=yes
        fi
        test "$directory" != libX11 || after_xlib=yes
    done
    if test "$found" != yes; then
        echo "invalid library resume point after libX11: $start" >&2
        exit 1
    fi
    if test "$start" = mesa; then
        pkg-config --exists x11 pixman-1 libdrm libva
    fi
fi
# Continue the release order after the separately validated core Xlib stage.
after_xlib=no
for directory in $libraries; do
    if test "$after_xlib" = no; then
        test "$directory" != libX11 || after_xlib=yes
        continue
    fi
    if test -n "$start"; then
        test "$directory" = "$start" || continue
        start=
    fi
    (
        cd "/usr/xenocara/lib/$directory"
        if test "$directory" = mesa && test "${XENOCARA_MESA_INCREMENTAL:-no}" = yes; then
            # Continue only after a clean guest shutdown, with unchanged
            # source/compiler/configuration. Filesystem recovery requires a
            # clean rebuild because completed objects/dependencies may be damaged.
            su build -c 'exec make all'
            make install
        elif test -f Makefile.bsd-wrapper; then
            make -f Makefile.bsd-wrapper build
        else
            make build
        fi
    )
    /sbin/ldconfig /usr/X11R6/lib
    printf 'XENOCARA_LIBRARY_BUILT: %s\n' "$directory"
done
test "$after_xlib" = yes
cd "$work"
cat > check.c <<'SOURCE_END'
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <pixman.h>
int main(void)
{
    uint32_t source = 0x80800000, destination = 0xff0000ff;
    pixman_image_t *src = pixman_image_create_bits(PIXMAN_a8r8g8b8,
        1, 1, &source, 4);
    pixman_image_t *dst = pixman_image_create_bits(PIXMAN_a8r8g8b8,
        1, 1, &destination, 4);
    assert(src != NULL && dst != NULL);
    pixman_image_composite32(PIXMAN_OP_OVER, src, NULL, dst,
        0, 0, 0, 0, 0, 0, 1, 1);
    assert(destination == 0xff80007f);
    pixman_image_unref(src);
    pixman_image_unref(dst);
    puts("PIXMAN_COMPOSITE_OK: premultiplied red over blue, exact ARGB result");
    return 0;
}
SOURCE_END
cc -O2 -Wall -Wextra -Werror $(pkg-config --cflags pixman-1) check.c \
    -Wl,-rpath,/usr/X11R6/lib $(pkg-config --libs pixman-1) -o check
./check
pkg-config --modversion x11 pixman-1 gl
printf 'XENOCARA_LIBRARIES_OK: remaining release libraries and pixel compositing\n'
