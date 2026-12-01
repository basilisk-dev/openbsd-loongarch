#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "PERL_BUILD_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
cd /usr/src/gnu/usr.bin/perl
/usr/bin/perl -MConfig -MPOSIX -MFcntl -MCompress::Raw::Zlib -e '
    die "wrong OS" unless $^O eq "openbsd";
    die "wrong arch" unless $Config{archname} =~ /^loongarch64-openbsd/;
    die "integer width" unless $Config{ivsize} == 8;
    my ($deflate, $status) = Compress::Raw::Zlib::Deflate->new();
    die "deflate init" unless $status == Compress::Raw::Zlib::Z_OK();
    my $plain = "LoongArch native Perl zlib test " x 1024;
    my $packed = "";
    $deflate->deflate($plain, $packed) == Compress::Raw::Zlib::Z_OK() or die "deflate";
    my $tail = "";
    $deflate->flush($tail) == Compress::Raw::Zlib::Z_OK() or die "flush";
    $packed .= $tail;
    my ($inflate, $inflstatus) = Compress::Raw::Zlib::Inflate->new();
    die "inflate init" unless $inflstatus == Compress::Raw::Zlib::Z_OK();
    my $unpacked = "";
    $inflate->inflate($packed, $unpacked) == Compress::Raw::Zlib::Z_STREAM_END() or die "inflate";
    die "compression round trip" unless $unpacked eq $plain;
    print "PERL_ZLIB_OK: shared XS extension compression round trip\n";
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
# Keep the interpreter, shared runtime and modules together for bootstrap reuse.
cd /
library=$(/usr/bin/perl -MConfig -e '
    die "expected shared Perl runtime" unless $Config{useshrplib} eq "true";
    die "unexpected library directory" unless $Config{glibpth} eq "/usr/lib";
    die "unexpected library name" unless $Config{libperl} =~ /\Alibperl\.so\.[0-9]+\.[0-9]+\z/;
    print "usr/lib/$Config{libperl}";
')
test -f "$library"
pax -w -x ustar -f /native-perl.tar usr/bin/perl usr/libdata/perl5 "$library"
test -s /native-perl.tar
sync
printf 'PERL_SHARED_LIBRARY_EXPORT_OK: %s\n' "$library"
printf 'PERL_EXPORT_OK: /native-perl.tar contains the installed runtime and modules\n'
