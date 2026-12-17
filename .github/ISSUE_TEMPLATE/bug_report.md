---
name: Build or runtime problem
about: Report a reproducible build, boot or runtime failure
title: ''
labels: ''
assignees: ''
---

## Version and environment

- Source commit and local changes:
- Image filename and SHA256 (if applicable):
- Host OS, compiler and QEMU version:
- Physical machine/CPU, firmware version and controller IDs (if applicable):

## Reproduction

Exact commands or boot steps, expected behavior and observed result:

## Evidence

Relevant log excerpt or last visible boot marker. For physical USB failures,
include the final `dispatch`, `htmsi` and probe `sent`/`hits` fields if present,
and whether the alive counter still changes. Text is enough; photos are optional.

State whether this is compilation, virtual hardware or physical hardware testing.
