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
# Install from a native make recipe, then verify exact metadata with release stat.
cat > install.mk <<'MAKE'
DESTDIR?=/make-work/dest
install:
	install -d -m 750 ${DESTDIR}/bin
	install -c -F -m 640 -o 1000 -g 1001 combined ${DESTDIR}/bin/output
.PHONY: install
MAKE
make -f install.mk install
cmp combined dest/bin/output
test "$(stat -f '%Lp:%u:%g' dest/bin/output)" = 640:1000:1001
test "$(stat -f '%Lp' dest/bin)" = 750
# Compare-and-copy must leave an identical destination inode and mtime intact.
before=$(stat -f '%i:%m' dest/bin/output)
install -C -m 640 -o 1000 -g 1001 combined dest/bin/output
test "$(stat -f '%i:%m' dest/bin/output)" = "$before"
# Preservation, backups, automatic parent creation and an empty /dev/null source.
touch -t 202802291234.56 combined
install -p -m 600 combined preserved
test "$(stat -f '%m' preserved)" = "$(stat -f '%m' combined)"
printf 'old contents\n' > backup
install -b -B .saved -m u=rw,g=r,o= combined backup
test "$(cat backup.saved)" = 'old contents'
cmp combined backup
test "$(stat -f '%Lp' backup)" = 640
install -D -m 644 combined nested/path/output
cmp combined nested/path/output
install -m 600 /dev/null empty
test "$(stat -f '%z:%Lp' empty)" = 0:600
# Invalid modes and absent sources must fail without damaging an existing target.
if install -m invalid combined backup; then exit 1; fi
if install missing-file backup; then exit 1; fi
cmp combined backup
printf 'INSTALL_OK: native make install, ownership, modes, timestamps and backups\n'
cd /
rm -r /make-work
sync
printf 'NATIVE_MAKE_OK: parallel recipes, dependencies, recursion and failure handling\n'
