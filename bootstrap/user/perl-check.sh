#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH MAKECONF=/etc/perl-mk.conf
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "PERL_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
ulimit -d 3145728
pwd_mkdb -p /etc/master.passwd
mkdir -p /var/run /usr/obj
dev_mkdb
case "${1:-configure}" in
configure)
    for name in yacc tsort awk sort nm; do
        cd /usr/src/usr.bin/$name
        make obj
        make -j 2 NOMAN=yes all
        make NOMAN=yes install
    done
    cd /usr/src/gnu/usr.bin/perl
    /bin/sh Configure -des -Dopenbsd_distribution=defined
    # Reconfiguration invalidates extension makefiles. Regenerate from each
    # parent rather than letting nested MakeMaker retries inherit a relative
    # PERL path with the wrong directory depth. Upstream has no Makefile files
    # under these directories; preserve objects and source Makefile.PL files.
    find cpan dist ext -name Makefile -type f -delete
    ;;
--resume-build)
    cd /usr/src/gnu/usr.bin/perl
    test -x miniperl
    test -f config.sh
    # Repair the retained Encode hierarchy without rerunning Configure or
    # invalidating the already compiled core and other XS extensions.
    find cpan/Encode -name Makefile -type f -delete
    ;;
*) exit 1 ;;
esac
make -j 2
make install.perl
exec /bin/sh /etc/perl-validate.sh
