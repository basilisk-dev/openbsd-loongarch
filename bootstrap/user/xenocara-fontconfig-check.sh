#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
cd /usr/xenocara/lib/fontconfig
make build
/sbin/ldconfig /usr/X11R6/lib
fontdir=/usr/X11R6/lib/X11/fonts/TTF
install -d "$fontdir"
install -m 644 /usr/xenocara/font/dejavu-ttf/ttf/DejaVuSans.ttf "$fontdir"
fc-query --format '%{family}\n' "$fontdir/DejaVuSans.ttf" | grep '^DejaVu Sans$'
fc-cache -f -v "$fontdir"
fc-match --format '%{family}\n' 'DejaVu Sans' | grep '^DejaVu Sans$'
fc-list --format '%{file}\n' | grep -F "$fontdir/DejaVuSans.ttf"
printf 'XENOCARA_FONTCONFIG_OK: native build, font query, cache, match and list\n'
