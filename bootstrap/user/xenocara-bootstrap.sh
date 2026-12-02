#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
# Run through check-installed-release.py --check-files downloads.
set -eu
: "${CHECK_HTTP_ROOT:?source archive HTTP root required}"
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
archive=/usr/xenocara-8.0.tar.gz
ftp -V -o "$archive" "$CHECK_HTTP_ROOT/xenocara.tar.gz"
# OpenBSD 8.0 base-key-authenticated SHA256.sig entry.
test "$(sha256 -q "$archive")" = 755a5df31871b07681599307c48582a04b8ff12d0f33bd6713227d995d0252c4
mkdir /usr/xenocara
install -d -o build -g wobj -m 770 /usr/xobj
tar -xzf "$archive" -C /usr/xenocara
rm "$archive"
cd /usr/xenocara
make bootstrap
make obj
make -C util/macros -f Makefile.bsd-wrapper build
make -C proto build
test -f /usr/X11R6/include/X11/X.h
test -f /usr/X11R6/share/xcb/xproto.xml
printf 'XENOCARA_BOOTSTRAP_OK: build infrastructure and protocol headers\n'
