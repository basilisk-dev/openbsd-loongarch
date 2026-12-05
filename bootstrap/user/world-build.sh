#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/world-mk.conf
world_jobs=${WORLD_JOBS:-1}
case $world_jobs in 1|2|4) ;; *) echo "invalid WORLD_JOBS" >&2; exit 1 ;; esac
world_make_build() {
    # Keep the validated serial invocation unchanged by default.
    if test "$world_jobs" -eq 1; then
        make build
    else
        make -j "$world_jobs" build
    fi
}
printf 'WORLD_JOBS: %s\n' "$world_jobs"
mount -u -w /
# Preserve a synced disk even when the first unsupported build rule fails.
trap 'status=$?; sync; if test "$status" -ne 0; then printf "WORLD_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 6291456
# Single-user boots do not run rc's loopback setup. Configure probes in
# nsd and unbound send local UDP traffic to test nonblocking socket behavior.
/sbin/ifconfig lo0 inet 127.0.0.1 up
/bin/sh /etc/clang-resource-install.sh
# Release includes uses Perl before make build reaches Perl's own directory.
# Check the installed target runtime before native seed builds and cleandir.
if test ! -x /usr/bin/perl; then
    printf 'WORLD_PREREQUISITE_FAILED: install the validated native Perl runtime first\n'
    exit 1
fi
/usr/bin/perl -MConfig -e '
    die "world build needs OpenBSD Perl\n" unless $^O eq "openbsd";
    die "world build needs LoongArch64 Perl\n"
        unless $Config{archname} =~ /^loongarch64-openbsd/;
    die "world build needs 64-bit Perl integers\n" unless $Config{ivsize} == 8;
'
printf 'WORLD_PREREQUISITES_OK: installed target Perl and Config module\n'
pwd_mkdb -p /etc/master.passwd
# The bootstrap root is smaller than an installed release. Populate the same
# directory hierarchy as etc/Makefile's distrib-dirs before library installs.
mtree -qdef /usr/src/etc/mtree/4.4BSD.dist -p / -U
test -d /usr/lib/pkgconfig
printf 'WORLD_DIRECTORIES_OK: release mtree directory hierarchy prepared\n'
mkdir -p /usr/obj /var/tmp /var/db /var/run
# Single-user bootstrap boots do not run rc's initial cache creation. The
# release build later uses ldconfig -R, which requires an existing hints file.
if test ! -f /var/run/ld.so.hints; then
    /sbin/ldconfig
fi
/sbin/ldconfig -r > /dev/null
printf 'WORLD_LINKER_HINTS_OK: runtime linker cache initialized and readable\n'
dev_mkdb
# GNU libraries need Texinfo tools before the build reaches gnu/usr.bin.
if ! command -v makeinfo > /dev/null || ! command -v install-info > /dev/null; then
    cd /usr/src/gnu/usr.bin/texinfo
    make -f Makefile.bsd-wrapper obj
    make -f Makefile.bsd-wrapper config.status
    (cd /usr/obj/gnu/usr.bin/texinfo/lib && make)
    (cd /usr/obj/gnu/usr.bin/texinfo/makeinfo && make && make install-binPROGRAMS)
    (cd /usr/obj/gnu/usr.bin/texinfo/util && make ginstall-info &&
        install -c -o root -g bin -m 555 ginstall-info /usr/bin/install-info)
fi
makeinfo --version
install-info --version
printf 'WORLD_MAKEINFO_OK: native documentation generator and index installer available\n'
# disklabel embeds its formatted manual before make build reaches usr.bin.
if ! command -v gzip > /dev/null || ! command -v hexdump > /dev/null; then
    for program in compress hexdump; do
        cd /usr/src/usr.bin/$program
        make obj
        make -j 2 NOMAN=yes all
        make NOMAN=yes install
    done
fi
test "$(printf 'world generator\n' | gzip -9c | gzip -dc)" = 'world generator'
test "$(printf A | hexdump -ve '1/1 "%02x"')" = 41
printf 'WORLD_MANUAL_GENERATORS_OK: native gzip and hexdump pipelines\n'
if ! command -v xargs > /dev/null; then
    cd /usr/src/usr.bin/xargs
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
fi
test "$(printf 'world generator\n' | xargs printf '%s:%s')" = 'world:generator'
printf 'WORLD_XARGS_OK: native argument-list generator\n'
# Autoconf's sed selection uses diff before the final usr.bin install.
if ! command -v diff > /dev/null; then
    cd /usr/src/usr.bin/diff
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
fi
printf 'world configure\n' > /tmp/world-diff-a
printf 'world changed\n' > /tmp/world-diff-b
diff /tmp/world-diff-a /tmp/world-diff-a
status=0
diff /tmp/world-diff-a /tmp/world-diff-b > /dev/null || status=$?
test "$status" -eq 1
rm -f /tmp/world-diff-a /tmp/world-diff-b
printf 'WORLD_DIFF_OK: native configure comparison utility\n'
# pkg_add formats its manuals before the build reaches Perl's tool install.
if test ! -x /usr/bin/pod2man; then
    mkdir -p /tmp/world-pod2man
    cp /usr/src/gnu/usr.bin/perl/cpan/podlators/scripts/pod2man.PL /tmp/world-pod2man/
    /usr/bin/perl /tmp/world-pod2man/pod2man.PL
    install -c -o root -g bin -m 555 /tmp/world-pod2man/pod2man /usr/bin/pod2man
    rm -rf /tmp/world-pod2man
fi
/usr/bin/pod2man --section=3p --official /usr/src/usr.sbin/pkg_add/OpenBSD/Intro.pod /tmp/world-pod2man.3p
grep '^\.TH ' /tmp/world-pod2man.3p > /dev/null
rm -f /tmp/world-pod2man.3p
printf 'WORLD_POD2MAN_OK: native Perl manual generator\n'
# Shared locale, terminal and timezone data need installed native generators.
for directory in usr.bin/mklocale usr.bin/tic usr.sbin/zic; do
    if ! command -v "${directory##*/}" > /dev/null; then
        cd /usr/src/$directory
        make obj
        make -j 2 NOMAN=yes all
        make NOMAN=yes install
    fi
done
mklocale -o /tmp/world-UTF-8.out /usr/src/share/locale/ctype/en_US.UTF-8.src
test -s /tmp/world-UTF-8.out
tic -C -x -r -e vt100,vt220,dumb /usr/src/share/termtypes/termtypes.master > /tmp/world-termcap
test -s /tmp/world-termcap
mkdir -p /tmp/world-zoneinfo
printf 'Zone World/UTC 0 - UTC\n' > /tmp/world-zone.src
zic -d /tmp/world-zoneinfo /tmp/world-zone.src
test -s /tmp/world-zoneinfo/World/UTC
rm -f /tmp/world-UTF-8.out /tmp/world-termcap /tmp/world-zone.src
rm -rf /tmp/world-zoneinfo
printf 'WORLD_SHARE_GENERATORS_OK: native locale, terminal and timezone data generators\n'
case "${1:-fresh}" in
fresh) ;;
--resume-after-clean)
    # Architecture Makefile.inc changes do not invalidate existing objects.
    # Rebuild the loader with its current TLS/stack-protector configuration.
    (cd /usr/src/libexec/ld.so && make clean)
    printf 'WORLD_LDSO_CLEAN_OK: loader objects invalidated for updated build flags\n'
    # A failed generator pipeline can leave a truncated manual.c behind.
    (cd /usr/src/sbin/disklabel && make clean)
    # Likewise, missing xargs can leave an empty magic database fragment.
    (cd /usr/src/usr.bin/file && make clean)
    # Add object directories for new LLVM tools in a retained world build.
    for tool in llvm-strings llvm-cxxfilt; do
        (cd /usr/src/gnu/usr.bin/clang/$tool && make obj)
    done
    cd /usr/src
    test -d /usr/obj/lib
    for tool in yacc tsort awk m4 lex nm mktemp sort join lorder; do
        command -v "$tool" > /dev/null
    done
    printf 'WORLD_RESUME_PREPARED_OK: reuse prior generator and object setup\n'
    /bin/sh /etc/binary-tools-check.sh --build
    world_make_build
    /bin/sh /etc/binary-tools-check.sh
    printf 'WORLD_BUILD_OK: resumed release make build completed\n'
    sync
    exit 0
    ;;
*) exit 1 ;;
esac
# Close the source-generator bootstrap cycle before the complete build.
# NOMAN applies only to these seed installs; make build below keeps defaults.
for name in yacc tsort awk m4 lex nm mktemp sort join lorder; do
    cd /usr/src/usr.bin/$name
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
printf 'WORLD_GENERATORS_OK: native source generators and archive-ordering tools installed\n'
cd /usr/src
make -j 2 obj
printf 'WORLD_OBJECTS_OK: release source object-directory traversal\n'
world_make_build
/bin/sh /etc/binary-tools-check.sh
printf 'WORLD_BUILD_OK: release make build completed\n'
sync
