#!/usr/bin/env python3
"""Discover more programs than the OpenBSD default descriptor limit allows."""
import os
from pathlib import Path
import resource
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
subprocess.run(['python3', str(root / 'tools/build-crunchgen.py')], check=True)
with tempfile.TemporaryDirectory(prefix='crunchgen-fds-', dir=root / 'build') as temp:
    work = Path(temp)
    (work / 'bin').mkdir()
    wrapper = work / 'bin/make'
    # crunchgen invokes make by name; use the already built release BSD make.
    wrapper.write_text('#!/bin/sh\nexec ' + shlex.quote(str(root / 'build/host/make/make')) + ' -r "$@"\n')
    wrapper.chmod(0o755)
    names = [f'command{i}' for i in range(96)]
    for name in names:
        directory = work / 'src' / name
        directory.mkdir(parents=True)
        (directory / 'Makefile').write_text(f'PROG={name}\nOBJS=main.o\n')
    (work / 'many.conf').write_text(f'srcdirs {work}/src\nprogs ' + ' '.join(names) + '\n')
    def limit_descriptors():
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    result = subprocess.run([str(root / 'build/host/crunchgen/crunchgen'), '-f',
                             '-E', 'many.conf'], cwd=work, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=dict(os.environ, PATH=str(work / 'bin') + ':' + os.environ['PATH']),
                            preexec_fn=limit_descriptors)
    if result.returncode:
        raise SystemExit(result.stdout)
    generated = (work / 'many.c').read_text()
    for name in names:
        assert f'_crunched_{name}_stub' in generated, name
    assert 'Too many open files' not in result.stdout
    upstream = root / 'upstream/openbsd-8.0/usr.sbin/crunchgen'
    original = work / 'crunchgen-original'
    subprocess.run(['cc', '-O2', '-include', str(root / 'tools/host/crunchgen-compat.h'),
                    *[str(upstream / name) for name in
                      ('crunchgen.c', 'crunchide.c', 'elf_hide.c', 'mangle.c')],
                    str(root / 'build/host/crunchgen/crunched_skel.c'),
                    '-lbsd', '-o', str(original)], check=True)
    failed = subprocess.run([str(original), '-f', '-E', 'many.conf'], cwd=work,
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env=dict(os.environ, PATH=str(work / 'bin') + ':' + os.environ['PATH']),
                            preexec_fn=limit_descriptors)
    assert failed.returncode != 0 and 'Too many open files' in failed.stdout
print('CRUNCHGEN_DESCRIPTORS_OK: 96 programs with RLIMIT_NOFILE=64')
print('CRUNCHGEN_NEGATIVE_CONTROL_OK: original release source exhausts descriptors')
