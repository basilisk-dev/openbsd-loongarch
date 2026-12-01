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
for name in yacc tsort awk sort nm; do
    cd /usr/src/usr.bin/$name
    make obj
    make -j 2 NOMAN=yes all
    make NOMAN=yes install
done
cd /usr/src/gnu/usr.bin/perl
/bin/sh Configure -des -Dopenbsd_distribution=defined
make -j 2
make install.perl
exec /bin/sh /etc/perl-validate.sh
