#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
mount -u -w /
llvm-min-tblgen --version
llvm-min-tblgen -gen-vt /etc/ValueTypes.td -o /tmp/GenVT.inc
# Exercise real generation, then repeat and compare its deterministic output.
test "$(wc -c < /tmp/GenVT.inc | tr -d ' ')" -gt 1000
case "$(cat /tmp/GenVT.inc)" in *i64*f64*) ;; *) exit 1;; esac
llvm-min-tblgen -gen-vt /etc/ValueTypes.td -o /tmp/GenVT.again
cmp /tmp/GenVT.inc /tmp/GenVT.again
printf 'def Broken : MissingClass;\n' > /tmp/invalid.td
if llvm-min-tblgen /tmp/invalid.td -o /tmp/invalid.out; then exit 1; fi
rm /tmp/GenVT.inc /tmp/GenVT.again /tmp/invalid.td
sync
printf 'TABLEGEN_OK: native LLVM generation, deterministic output and invalid-input rejection\n'
