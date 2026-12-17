# Contribution roadmap

These are outstanding tasks, not promises of support or completion dates.
Start a discussion or issue before a large redesign so work can be coordinated.

| Priority | Task | Useful completion evidence |
| --- | --- | --- |
| Current blocker | Restore physical desktop USB interrupt delivery | Repeatable keyboard events and USB storage I/O on the affected desktop, with source commit and controller diagnostics. Start with the [Linux comparison](linux-interrupt-comparison.md). |
| Reproducibility | Turn the native build/checkpoint chain into a documented release pipeline | A fresh clone and authenticated archives produce base/X sets and installer without private historical VM images; record inputs and commands. |
| Hardware coverage | Qualify ACPI resources, PCI interrupts/DMA and devices on more boards | Board/firmware-specific evidence, generic discovery code, and updates separating compile, virtual and physical validation. |
| Boot coverage | Investigate black-screen boot failures on the EA EXCELSIOR NL38-N11 and ASUS XC-LS3A6M after desktop input works | Identify the last completed loader/kernel stage and validate generic corrections on the affected machines. |
| Driver coverage | Exercise compiled network, graphics and peripheral drivers | Functional tests and documented exclusions in [driver coverage](driver-coverage.md), without unnecessary shared-driver changes. |
| Maintenance | Prepare the next upstream release rebase | Authenticate new sources, review every changed overlay baseline, rebuild and repeat installation/runtime qualification. A version-string update is insufficient. |
| Distribution | Publish reproducible development artifacts with provenance | Checksums, source tag, clear limitations and familiar release paths; signing/hosting policy before an endorsed release. |
| Later | Build and qualify packages | A functioning base system and release pipeline first; no claim of a usable public package repository yet. |

Smaller starting tasks include checking the first-build instructions on a second
host, improving regression coverage for a concrete failure, verifying a driver
record against the kernel configuration, and removing dependence on a particular
historical build image from one tool. Include reproducible evidence with changes.
