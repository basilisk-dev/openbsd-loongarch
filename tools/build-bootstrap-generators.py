#!/usr/bin/env python3
"""Cross-build initial OpenBSD m4/lex executables using host source generators.

Generated sources stay in build/. Native tests regenerate them with the target
executables; these seeds only break the m4/lex bootstrap dependency cycle.
"""
import concurrent.futures
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
os.chdir(root)
subprocess.run(['python3', 'tools/build-yacc.py'], check=True)
release = root/'upstream/openbsd-8.0'
make = [str(root/'build/host/make/make'), '-r', '-m', str(release/'share/mk')]
cc = str(root/'build/cross-sdk/bin/loongarch64-openbsd-clang')
for name in ('m4', 'lex'):
    source = release/'usr.bin'/name
    out = root/'build/bootstrap-generators'/name
    out.mkdir(parents=True, exist_ok=True)
    body = (source/'Makefile').read_text().replace('.include <bsd.prog.mk>', '')
    body = body.replace('${.CURDIR}', str(source))
    query = out/'Makefile'
    query.write_text('.PATH: '+str(source)+'\n'+body+'\nSELECTED:=${SRCS}\n')
    files = subprocess.check_output(make+['-f', str(query), '-V', 'SELECTED'],
        cwd=out, text=True).split()
    for filename in files:
        if filename.endswith('.y'):
            subprocess.run([os.environ.get('YACC', str(root/'build/host/yacc/yacc')), '-d', '-o',
                str(out/Path(filename).with_suffix('.c')), str(source/filename)], check=True)
        elif filename.endswith('.l'):
            subprocess.run([os.environ.get('LEX', 'flex'), '-o',
                str(out/Path(filename).with_suffix('.c')), str(source/filename)], check=True)
    if name == 'lex':
        (out/'skel.c').unlink(missing_ok=True)
        subprocess.run(make+['-f', str(query), 'skel.c'], cwd=out, check=True)
    flags = ['-O2', '-I'+str(out), '-I'+str(source),
        '-DHAVE_CONFIG_H' if name == 'lex' else '-DEXTENDED']
    def compile(filename):
        filename = str(Path(filename).with_suffix('.c'))
        path = out/filename if (out/filename).exists() else source/filename
        obj = out/Path(filename).with_suffix('.o')
        result = subprocess.run([cc, *flags, '-c', str(path), '-o', str(obj)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return obj, result.returncode, result.stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(compile, files))
    (out/'build.log').write_text(''.join(log for _, _, log in results))
    if any(code for _, code, _ in results):
        raise SystemExit(f'{name} compilation failed: {out}/build.log')
    with (out/'link.log').open('w') as log:
        subprocess.run([cc, *[str(obj) for obj, _, _ in results], '-lm', '-lutil',
            '-o', str(out/name)], check=True, stdout=log, stderr=subprocess.STDOUT)
    print(out/name, flush=True)
