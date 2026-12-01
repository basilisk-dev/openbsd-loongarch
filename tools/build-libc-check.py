#!/usr/bin/env python3
"""Cross-build a C integration test using the port's libc syscall definitions."""
from pathlib import Path
import os
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3', 'tools/build-user-headers.py'], check=True)
out = root / 'build/libc-check'
out.mkdir(exist_ok=True)
flags = [os.environ.get('CLANG', 'clang'), '--target=loongarch64-unknown-openbsd',
         '-march=loongarch64', '-mabi=lp64d', '-mno-relax', '-fno-pic', '-fno-pie',
         '-ffreestanding', '-fno-stack-protector', '-O2', '-gdwarf-4', '-nostdinc',
         '-Ibuild/user-sysroot/usr/include', '-Iport/lib/libc/arch/loongarch64']
objects = []
def compile(source, name, extra=()):
    obj = out / (name + '.o')
    subprocess.run(flags[:1] + list(extra) + flags[1:] + ['-c', str(source), '-o', str(obj)], check=True)
    objects.append(str(obj))
for name in ['close', 'open', 'read', 'reboot', 'getpid', '__set_tcb', '_exit', 'kill', 'sigaction', 'wait4',
             'mmap', 'munmap', 'thrkill', 'getthrid', 'sched_yield']:
    macro = ('RSYSCALL_HIDDEN(sigaction)' if name == 'sigaction' else
             'PSEUDO_NOERROR(_exit,exit)' if name == '_exit' else
             f'RSYSCALL_NOERROR({name})' if name in ('getpid', '__set_tcb', 'getthrid', 'sched_yield') else
             f'RSYSCALL({name})')
    source = out / (name + '.S')
    source.write_text('#include "SYS.h"\n' + macro + '\n')
    compile(source, name)
libc = root / 'upstream/openbsd-8.0/lib/libc'
for name, subdir in [('strlen', 'string'), ('errno', 'gen'), ('sigsetops', 'gen'),
                     ('w_sigaction', 'sys'), ('w_sigprocmask', 'sys'), ('mcount', 'gmon')]:
    compile(libc / subdir / (name + '.c'), name,
            ['-D__LIBC__', '-I' + str(libc / 'include'),
             '-I' + str(libc / 'hidden'), '-include', 'namespace.h'])
for name in ['fpenv', 'fabs', 'fabsl']:
    compile(root / 'port/lib/libc/arch/loongarch64/gen' / (name + '.c'), name,
            ['-D__LIBC__', '-I' + str(libc / 'include'),
             '-I' + str(libc / 'hidden'), '-include', 'namespace.h'])
for name in ['sigpending', 'sigprocmask', 'sigsuspend', 'brk', 'sbrk', 'Ovfork', 'tfork_thread']:
    compile(root / 'port/lib/libc/arch/loongarch64/sys' / (name + '.S'), name)
compile(root / 'bootstrap/user/signal-check.c', 'signal-check')
compile(root / 'bootstrap/user/heap-check.c', 'heap-check')
compile(root / 'bootstrap/user/process-check.c', 'process-check')
for name in ['_setjmp', 'setjmp', 'sigsetjmp']:
    compile(root / 'port/lib/libc/arch/loongarch64/gen' / (name + '.S'), name)
compile(root / 'bootstrap/user/jump-check.c', 'jump-check')
compile(root / 'bootstrap/user/jump-register-check.S', 'jump-register-check')
compile(root / 'bootstrap/user/thread-check.c', 'thread-check')
compile(root / 'bootstrap/user/thread-entry.S', 'thread-entry')
compile(root / 'bootstrap/user/profile-check.c', 'profile-check')
compile(root / 'bootstrap/user/profile-call.S', 'profile-call')
compile(root / 'bootstrap/user/profile-asm.S', 'profile-asm', ['-DPROF'])
compile(root / 'bootstrap/user/profile-sample.c', 'profile-sample', ['-pg'])
compile(root / 'bootstrap/user/libc-check.c', 'main')
compile(root / 'bootstrap/user/libc-entry.S', 'entry')
subprocess.run([os.environ.get('LD_LLD', 'ld.lld'), '-m', 'elf64loongarch',
                '--no-relax', '-T', 'bootstrap/user/link.ld', *objects,
                '-o', str(out / 'init')], check=True)
print(out / 'init')
