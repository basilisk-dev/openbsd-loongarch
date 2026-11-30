#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
mount -u -w /
mkdir /make-work
cd /make-work
cat > Makefile <<'MAKE'
.include "settings.mk"
PARTS=one two three four
all: combined recursive
.for part in ${PARTS}
${part}: input
	@printf '%s:%s\n' '${part}' '${VALUE}' > ${.TARGET}
.endfor
combined: ${PARTS}
	@cat ${.ALLSRC} > ${.TARGET}
	@echo built >> builds
recursive:
	@${MAKE} -r -f sub.mk result
.PHONY: all recursive fail
fail:
	@false
MAKE
printf 'VALUE=loongarch64\n' > settings.mk
cat > sub.mk <<'MAKE'
result:
	@echo recursive-ok > result
MAKE
printf 'source\n' > input
test "$(make -V MACHINE)" = loongarch64
test "$(make -V MACHINE_ARCH)" = loongarch64
test "$(make -V MACHINE_CPU)" = loongarch64
test "$(make -V VALUE)" = loongarch64
make -j 4 all
test "$(cat combined)" = 'one:loongarch64
two:loongarch64
three:loongarch64
four:loongarch64'
test "$(cat result)" = recursive-ok
make -q combined
make -j 4 all
test "$(wc -l < builds | tr -d ' ')" = 1
# An older prerequisite must not cause a rebuild; a newer one must.
touch -t 202001010000 input
make -q combined
touch -t 203001010000 input
if make -q combined; then exit 1; fi
make -j 4 combined
test "$(wc -l < builds | tr -d ' ')" = 2
if make -j 4 fail; then exit 1; fi
make -n fail > dry-run
test "$(cat dry-run)" = false
cd /
rm -r /make-work
sync
printf 'NATIVE_MAKE_OK: parallel recipes, dependencies, recursion and failure handling\n'
