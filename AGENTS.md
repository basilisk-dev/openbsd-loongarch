# Repository workflow

The user requests that work be committed on `master`, including subsequent
changes. Commit coherent changes after appropriate validation, and describe
any remaining limitations honestly. Keep downloaded upstream sources pristine;
port code and adaptation scripts belong in this repository. Do not commit
`build/`, `downloads/`, or `upstream/` artifacts.

Use KVM for subsequent QEMU runs on this LoongArch Linux host (`-accel kvm
-cpu host`; use `sg kvm -c` when needed for group access). Do not silently
fall back to TCG. Report KVM failures and investigate them.
