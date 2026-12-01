#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
ulimit -d 786432
mkdir -p /tmp/bootstrap-tools
cd /tmp/bootstrap-tools
test "$(arch -s)" = loongarch64
pwd_mkdb -p /etc/master.passwd
mkdir -p /var/run
dev_mkdb
test -s /var/run/dev.db
test "$(su root -c 'id -u')" = 0
test "$(getent passwd root | cut -d: -f3)" = 0
test "$(getent group wheel | cut -d: -f3)" = 0
if getent passwd nonexistent_bootstrap_user; then exit 1; fi
test "$(jot -s , 4 2 8 2)" = 2,4,6,8
test "$(jot -s , -w %.1f 3 0.5 1.5)" = 0.5,1.0,1.5
df -Pk / > root-space
grep '^/dev/sd0a ' root-space
df -i / > root-inodes
grep '^/dev/sd0a ' root-inodes
printf 'alpha\nbeta\ngamma\n' > left
printf 'beta\ndelta\ngamma\n' > right
test "$(comm -12 left right)" = "$(printf 'beta\ngamma')"
test "$(comm -23 left right)" = alpha
split -l 2 left chunk
cat chunkaa chunkab > recombined
cmp left recombined
test "$(wc -l < chunkaa | tr -d ' ')" = 2
test "$(wc -l < chunkab | tr -d ' ')" = 1
printf 'BUILD_LOOKUPS_OK: passwd/group lookups and integer/fractional sequences\n'
test "$(expr 37 + 5)" = 42
test "$(expr loongarch64 : 'loongarch\([0-9]*\)')" = 64
mkdir empty
rmdir empty
test ! -d empty
touch ownership
chown 37:42 ownership
test "$(stat -f '%u:%g' ownership)" = 37:42
chgrp 43 ownership
test "$(stat -f '%u:%g' ownership)" = 37:43
chown 0:0 ownership
printf 'CONFIGURE_TOOLS_OK: architecture, expressions, directory removal and ownership aliases\n'
printf 'alpha 17\nbeta 23\n' > text
test "$(grep '^alpha' text)" = 'alpha 17'
test "$(egrep '^(alpha|beta)' text | wc -l | tr -d ' ')" = 2
test "$(fgrep 'beta 23' text)" = 'beta 23'
cat > sample.c <<'C'
int generated_function(void) { return 37; }
C
ctags -f tags sample.c
grep '^generated_function' tags
cat > payload.x <<'RPC'
struct payload {
    unsigned int number;
    string name<32>;
    hyper counter;
};
RPC
rpcgen -C -h -o payload.h payload.x
rpcgen -C -c -o payload_xdr.c payload.x
cat > check.c <<'C'
#include <rpc/rpc.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "payload.h"
int main(void)
{
    char buffer[256];
    struct payload input = { 37, "LoongArch", INT64_C(0x1122334455667788) };
    struct payload output = {0};
    XDR stream;
    xdrmem_create(&stream, buffer, sizeof(buffer), XDR_ENCODE);
    if (!xdr_payload(&stream, &input)) return 1;
    unsigned length = xdr_getpos(&stream);
    xdr_destroy(&stream);
    xdrmem_create(&stream, buffer, length, XDR_DECODE);
    if (!xdr_payload(&stream, &output)) return 2;
    if (output.number != input.number || strcmp(output.name, input.name) ||
        output.counter != input.counter || xdr_getpos(&stream) != length) return 3;
    xdr_destroy(&stream);
    xdr_free((xdrproc_t)xdr_payload, (char *)&output);
    puts("RPC_GENERATOR_OK: native cpp/rpcgen and generated XDR encode/decode");
    return 0;
}
C
cc -O2 check.c payload_xdr.c -o check
./check
mkdir -p man/man1
cat > man/man1/loongfixture.1 <<'MAN'
.\" $OpenBSD$
.Dd $Mdocdate$
.Dt LOONGFIXTURE 1
.Os
.Sh NAME
.Nm loongfixture
.Nd manual rendering and indexing fixture
.Sh DESCRIPTION
LoongArch documentation works.
MAN
mandoc -Tlint man/man1/loongfixture.1
mandoc -Tascii man/man1/loongfixture.1 > manual.txt
grep 'LoongArch documentation works.' manual.txt
mandoc -Thtml man/man1/loongfixture.1 > manual.html
grep 'LoongArch documentation works.' manual.html
mandoc -Tmarkdown man/man1/loongfixture.1 > manual.md
grep 'LoongArch documentation works.' manual.md
makewhatis "$PWD/man"
test -s man/mandoc.db
apropos -M "$PWD/man" loongfixture > search.txt
grep 'manual rendering and indexing fixture' search.txt
man -M "$PWD/man" -w loongfixture > manual-path
grep '/man1/loongfixture.1' manual-path
printf 'MANDOC_OK: ASCII, HTML, Markdown, lint, database search and manual lookup\n'
cd /
rm -r /tmp/bootstrap-tools
sync
printf 'BOOTSTRAP_TOOLS_OK: release grep aliases, ctags and RPC source generation\n'
