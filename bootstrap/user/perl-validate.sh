#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "PERL_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
cd /usr/src/gnu/usr.bin/perl
/usr/bin/perl -MConfig -MPOSIX -MFcntl -e '
    die "wrong OS" unless $^O eq "openbsd";
    die "wrong arch" unless $Config{archname} =~ /^loongarch64-openbsd/;
    die "integer width" unless $Config{ivsize} == 8;
    my @values = map { $_ * $_ } 1..100;
    die "arithmetic" unless $values[-1] == 10000;
    my $pid = fork(); defined $pid or die "fork: $!";
    if (!$pid) { exit 37; }
    waitpid($pid, 0) == $pid or die "waitpid: $!";
    die "child status" unless ($? >> 8) == 37;
    print "NATIVE_PERL_OK: $Config{archname}, modules, arithmetic and fork/wait\n";
'
# Regenerate with the newly installed target interpreter and compare the seed.
/usr/bin/perl gen_syscall_emulator.pl > syscall_emulator.native.c
cmp syscall_emulator.c syscall_emulator.native.c
printf 'PERL_SYSCALL_GENERATOR_OK: native output matches target-header bootstrap\n'
# Keep the installed interpreter and modules together for bootstrap reuse.
cd /
pax -w -x ustar -f /native-perl.tar usr/bin/perl usr/libdata/perl5
test -s /native-perl.tar
sync
printf 'PERL_EXPORT_OK: /native-perl.tar contains the installed runtime and modules\n'
