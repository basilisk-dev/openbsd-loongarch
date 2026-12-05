"""Create a merged, read-only-by-convention LLVM source view without editing upstream."""
from pathlib import Path


def prepare(root):
    original = root/'upstream/openbsd-8.0/gnu/llvm'
    adapted = root/'port/gnu/llvm'
    output = root/'build/llvm-source'

    def merge(source, port, target):
        if target.is_symlink():
            if target.resolve() != source.resolve():
                raise ValueError('unexpected LLVM directory link: ' + str(target))
            target.unlink()
        target.mkdir(parents=True, exist_ok=True)
        names = {p.name for p in source.iterdir()} if source.is_dir() else set()
        if port.is_dir():
            names.update(p.name for p in port.iterdir())
        for name in sorted(names):
            old, new, dest = source/name, port/name, target/name
            if new.is_dir():
                merge(old, new, dest)
                continue
            selected = new if new.exists() else old
            if dest.is_symlink():
                if dest.resolve() == selected.resolve():
                    continue
                if dest.resolve() not in (old.resolve(), new.resolve()):
                    raise ValueError('unexpected LLVM source link: ' + str(dest))
                dest.unlink()
            elif dest.exists():
                raise ValueError('refusing to replace LLVM source view file: ' + str(dest))
            dest.symlink_to(selected.resolve())

    merge(original, adapted, output)
    return output
