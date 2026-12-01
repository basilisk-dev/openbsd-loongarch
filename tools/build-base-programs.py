#!/usr/bin/env python3
"""Cross-link initial unmodified release programs against static target libraries."""
import argparse
import concurrent.futures
import gzip
import os
from pathlib import Path
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
release = root/'upstream/openbsd-8.0'
out = root/'build/base-programs'
out.mkdir(exist_ok=True)
flags = [os.environ.get('CLANG','clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
    '-fno-emulated-tls', '-ffreestanding', '-fno-stack-protector', '-O2',
    '-gdwarf-4', '-nostdinc', '-I'+str(root/'build/user-sysroot/usr/include')]
make = [str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk')]
programs = ['ksh', 'echo', 'cat', 'true', 'false', 'test', 'pwd', 'sleep', 'printf', 'init', 'reboot', 'mount', 'mount_ffs', 'fsck_ffs',
             'dd', 'cp', 'mv', 'rm', 'mkdir', 'ln', 'chmod', 'sync', 'cmp', 'ifconfig', 'ping', 'route', 'pwd_mkdb', 'id', 'login', 'getty', 'su', 'login_passwd', 'encrypt', 'uname', 'ls', 'date', 'sysctl', 'hostname', 'env', 'find', 'sed', 'head', 'tail', 'wc', 'tee', 'cut', 'tr', 'uniq', 'basename', 'dirname', 'touch', 'readlink', 'dmesg', 'ps', 'fstat', 'vmstat', 'pax', 'compress', 'make', 'xinstall', 'stat', 'mtree', 'ldconfig', 'openssl', 'nc', 'grep', 'ctags', 'rpcgen', 'expr', 'rmdir', 'arch', 'getent', 'jot', 'df', 'dev_mkdb', 'config', 'comm', 'split', 'logname', 'mandoc', 'mount_msdos', 'mount_cd9660', 'umount', 'tcpdump', 'vnconfig', 'newfs', 'disklabel', 'fdisk', 'newfs_msdos', 'installboot', 'mknod', 'dhcpleased', 'resolvd']
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('programs', nargs='*', help='build only these selected release programs')
selected = parser.parse_args().programs or programs
if set(selected) - set(programs):
    parser.error('unknown program selection')
for name in selected:
    if name in ('init', 'reboot', 'mount', 'mount_ffs', 'fsck_ffs', 'ifconfig', 'ping', 'route', 'sysctl', 'dmesg', 'mount_msdos', 'mount_cd9660', 'umount', 'vnconfig', 'newfs', 'disklabel', 'fdisk', 'newfs_msdos', 'mknod', 'dhcpleased', 'resolvd'):
        directory = 'sbin'
    elif name in ('true', 'false', 'printf', 'cmp', 'id', 'login', 'su', 'encrypt', 'uname', 'env', 'find', 'sed', 'head', 'tail', 'wc', 'tee', 'cut', 'tr', 'uniq', 'basename', 'dirname', 'touch', 'readlink', 'fstat', 'vmstat', 'compress', 'make', 'xinstall', 'stat', 'openssl', 'nc', 'grep', 'ctags', 'rpcgen', 'arch', 'getent', 'jot', 'comm', 'split', 'logname', 'mandoc'):
        directory = 'usr.bin'
    elif name in ('pwd_mkdb', 'mtree', 'dev_mkdb', 'config', 'tcpdump', 'installboot'):
        directory = 'usr.sbin'
    elif name in ('getty', 'login_passwd'):
        directory = 'libexec'
    else:
        directory = 'bin'
    source = release/directory/name
    if name == 'ldconfig':
        source = release/'libexec/ld.so/ldconfig'
    dest = out/name
    dest.mkdir(exist_ok=True)
    makefile = root/'port/usr.sbin/installboot/Makefile' if name == 'installboot' else source/'Makefile'
    body = makefile.read_text().replace('.include <bsd.prog.mk>', '')
    (dest/'Makefile').write_text('MACHINE=loongarch64\nMACHINE_ARCH=loongarch64\nCOMPILER_VERSION=clang\n'+body+'\nSRCS?=${PROG}.c\nSELECTED:=${SRCS}\n')
    sources = subprocess.check_output(make+['-f',str(dest/'Makefile'),'-V','SELECTED'],cwd=source,text=True).split()
    extras = ['-DEMACS','-DVI','-I'+str(release/'lib/libc/gen')] if name == 'ksh' else ['-DDEBUGSHELL','-DSECURE'] if name == 'init' else []
    if name in ('openssl', 'nc'):
        extras += ['-I'+str(root/'build/tls-include')]
    if name == 'openssl':
        extras += ['-DLIBRESSL_INTERNAL']
    if name == 'vmstat':
        extras += ['-D_LIBKVM']
    search = [source]
    if name == 'installboot':
        search.insert(0, root/'port/usr.sbin/installboot')
        extras += ['-I'+str(source)]
    if name == 'newfs_msdos':
        search.insert(0, root/'port/sbin/newfs_msdos')
    if name == 'ldconfig':
        search += [source.parent]
    if name == 'make':
        search += [source/'lst.lib']
        extras += ['-iquote', str(source), '-DMAKE_BSIZE=256', '-DDEFMAXJOBS=4',
            '-I'+str(root/'build/host/make')]
    if name in ('mount_ffs', 'mount_msdos', 'mount_cd9660'):
        search += [release/'sbin/mount']
    if name == 'newfs':
        search += [release/'sbin/mount', release/'sbin/disklabel']
        extras += ['-DMFS']
    if name in ('disklabel', 'fdisk'):
        # Match the release's NOMAN=yes bootstrap manual payload.
        manual = gzip.compress(b'no manual\n', mtime=0)
        (dest/'manual.c').write_text('const unsigned char manpage[] = {' +
            ','.join(str(byte) for byte in manual) +
            '};\nconst int manpage_sz = sizeof(manpage);\n')
        search.insert(0, dest)
    if name == 'fsck_ffs':
        search += [release/'sbin/fsck', release/'sys/ufs/ffs']
    if name == 'config':
        subprocess.run(['bison', '-y', '-d', '-o', str(dest/'gram.c'),
            str(source/'gram.y')], check=True)
        subprocess.run(['flex', '-o', str(dest/'scan.c'),
            str(source/'scan.l')], check=True)
        sources = [str(Path(filename).with_suffix('.c')) for filename in sources]
        search.insert(0, dest)
    if name == 'resolvd':
        extras += ['-I'+str(release/'lib/libevent')]
    if name == 'dhcpleased':
        subprocess.run([str(root/'build/host/yacc/yacc'), '-o', str(dest/'parse.c'),
            str(source/'parse.y')], check=True)
        sources = [str(Path(filename).with_suffix('.c')) for filename in sources]
        search.insert(0, dest)
        extras += ['-iquote', str(source), '-I'+str(release/'lib/libevent')]
    if name == 'tcpdump':
        search += [release/'sys/net', release/'sbin/pfctl', release/'usr.sbin/hostapd']
        extras += ['-I'+str(release/'lib/libpcap'), '-I'+str(root/'build/tls-include'),
                   '-DCSLIP', '-DPPP', '-DHAVE_FDDI', '-DETHER_SERVICE',
                   '-DHAVE_ETHER_NTOHOST', '-DINET6', '-DFAKE_PF_KERNEL']
    extras += ['-I'+str(path) for path in search]
    def compile(filename):
        obj = dest/(Path(filename).stem+'.o')
        result = subprocess.run(flags+extras+['-I'+str(source),'-c',str(next(path/filename for path in search if (path/filename).exists())),'-o',str(obj)],
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        return obj, result.returncode, result.stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(compile, sources))
    (dest/'build.log').write_text(''.join(log for _,_,log in results))
    if any(code for _,code,_ in results):
        raise SystemExit(f'{name} compile failed: {dest}/build.log')
    libs = ['build/curses/libcurses.a'] if name == 'ksh' else ['build/libutil/libutil.a'] if name in ('init','reboot','mount','fsck_ffs','pwd_mkdb','login','getty','login_passwd','ls','date','wc','make','df','mandoc','umount','vnconfig','newfs','disklabel','fdisk','newfs_msdos','installboot','mknod') else []
    if name in ('openssl', 'nc'):
        libs += ['build/libtls/libtls.a', 'build/libssl/libssl.a', 'build/libcrypto/libcrypto.a']
    if name in ('compress', 'grep', 'mandoc'):
        libs += ['build/libz/libz.a']
    if name in ('dmesg', 'ps', 'fstat', 'vmstat', 'config'):
        libs += ['build/libkvm/libkvm.a']
    if name == 'dhcpleased':
        libs += ['build/libevent/libevent.a', 'build/libutil/libutil.a']
    if name == 'tcpdump':
        libs += ['build/libpcap/libpcap.a', 'build/libcrypto/libcrypto.a']
    if name == 'jot':
        libs += ['build/libm/libm.a']
    if name in ('ifconfig', 'ping'):
        libs += ['build/libutil/libutil.a', 'build/libm/libm.a']
    cmd = [os.environ.get('LD_LLD','ld.lld'), '-m','elf64loongarch','--no-relax',
        '-T','bootstrap/user/static.ld','build/csu/crt0.o','build/csu/crtbegin.o',
        *[str(obj) for obj,_,_ in results], *libs, 'build/libc/libc.a',
        'build/compiler-rt/libcompiler_rt.a','build/csu/crtend.o','-o',str(dest/name)]
    result = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    with (dest/'build.log').open('a') as log:log.write(result.stdout)
    if result.returncode:raise SystemExit(f'{name} link failed: {dest}/build.log')
    print(dest/name)
