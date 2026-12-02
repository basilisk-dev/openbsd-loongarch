#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
cd /usr/xenocara/lib
df -k /usr
test "$(df -k /usr | awk 'NR == 2 {print $4}')" -gt 1000000
xcb=$(make -V XCB_LIBS)
# Preserve the release dependency order without propagating a SUBDIR override
# into recursive submakes. Previously validated font libraries stay installed.
for directory in libxtrans libXau libXdmcp $xcb libX11; do
    (
        cd "/usr/xenocara/lib/$directory"
        if test -f Makefile.bsd-wrapper; then
            make -f Makefile.bsd-wrapper build
        else
            make build
        fi
    )
    printf 'XENOCARA_LIBRARY_BUILT: %s\n' "$directory"
done
/sbin/ldconfig /usr/X11R6/lib
work=$(mktemp -d /tmp/xlib-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
cat > check.c <<'SOURCE_END'
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/Xauth.h>
#include <X11/keysym.h>
#include <xcb/xcb.h>
int main(void)
{
    char *host = NULL;
    int display, screen, x, y;
    unsigned int width, height;
    assert(xcb_parse_display("localhost:12.3", &host, &display, &screen));
    assert(strcmp(host, "localhost") == 0 && display == 12 && screen == 3);
    free(host);
    assert(XParseGeometry("80x24+10-20", &x, &y, &width, &height) ==
        (WidthValue | HeightValue | XValue | YValue | YNegative));
    assert(width == 80 && height == 24 && x == 10 && y == -20);
    assert(XStringToKeysym("Return") == XK_Return);
    assert(strcmp(XKeysymToString(XK_Return), "Return") == 0);
    FILE *file = tmpfile();
    assert(file != NULL);
    Xauth auth = { FamilyLocal, 4, "test", 2, "12", 3, "MIT", 4, "abcd" };
    assert(XauWriteAuth(file, &auth));
    rewind(file);
    Xauth *copy = XauReadAuth(file);
    assert(copy != NULL && copy->family == auth.family);
    assert(copy->address_length == 4 && memcmp(copy->address, "test", 4) == 0);
    assert(copy->number_length == 2 && memcmp(copy->number, "12", 2) == 0);
    assert(copy->name_length == 3 && memcmp(copy->name, "MIT", 3) == 0);
    assert(copy->data_length == 4 && memcmp(copy->data, "abcd", 4) == 0);
    XauDisposeAuth(copy);
    assert(fclose(file) == 0);
    puts("XLIB_RUNTIME_OK: XCB display parsing, Xlib geometry/keysyms, Xau roundtrip");
    return 0;
}
SOURCE_END
cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include check.c \
    -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lX11 -lxcb -lXau -o check
./check
printf 'XENOCARA_XLIB_OK: native transport, authorization, XCB and Xlib libraries\n'
