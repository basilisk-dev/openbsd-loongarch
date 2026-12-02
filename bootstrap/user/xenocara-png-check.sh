#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
cd /usr/xenocara/lib/libpng
make -f Makefile.bsd-wrapper build
cd obj
cc -O2 -Wall -I. -I/usr/xenocara/lib/libpng \
    /usr/xenocara/lib/libpng/pngtest.c .libs/libpng16.a -lz -lm -o pngtest
./pngtest /usr/xenocara/lib/libpng/pngtest.png
printf 'XENOCARA_PNG_OK: native libpng build and upstream image roundtrip\n'
