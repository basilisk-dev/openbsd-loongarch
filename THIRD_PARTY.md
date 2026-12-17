# Third-party sources and notices

The root [LICENSE](LICENSE) covers original project material. It does not
replace the licenses of adapted upstream files. Existing file headers and
notices are retained and govern those files.

| Material | Origin and accompanying terms |
| --- | --- |
| OpenBSD file adaptations under `port/` | OpenBSD 8.0 release sources; retain each file's existing notices. The pristine hashes of overlapping files are recorded in [upstream-baseline.json](docs/upstream-baseline.json). |
| `port/gnu/llvm/llvm/` | LLVM sources as shipped in OpenBSD 8.0; [LLVM license text](licenses/LLVM.txt), including LLVM exceptions and legacy notices. |
| `port/gnu/llvm/clang/` | Clang sources as shipped in OpenBSD 8.0; [Clang license text](licenses/Clang.txt). |
| `port/gnu/llvm/compiler-rt/` | Compiler-RT sources as shipped in OpenBSD 8.0; [Compiler-RT license text](licenses/Compiler-RT.txt). |
| Imported shared drivers, including DRM | Adapted files retain their existing copyright and permission notices; they are not relicensed by the project's ISC license. |

The three license texts are unmodified copies of
`upstream/openbsd-8.0/gnu/llvm/{llvm,clang,compiler-rt}/LICENSE.TXT` from the pinned
source tree. Full upstream archives and Xenocara sources are fetched separately
and retain their own licenses. Release binaries require the notices applicable
to their complete contents, not just this overlay repository.

Hardware documentation and Linux implementation references are linked in the
engineering notes. Those references describe the investigation; they do not
relicense external code. Preserve provenance and applicable notices when adding
any new third-party material.
