/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_SECONDARY_H_
#define _MACHINE_SECONDARY_H_
#define SECONDARY_PGDH 0
#define SECONDARY_REFILL 8
#define SECONDARY_EXCEPTION 16
#define SECONDARY_STACK 24
#define SECONDARY_CPU 32
#define SECONDARY_ENTRY 40
#ifndef __ASSEMBLER__
/* Record is physically addressed by a CPU-ID-indexed table, immutable until
 * CPU entry. loongarch_ipi_boot_arg() publishes the physical record pointer.
 * pgdh/refill are physical; exception/stack/cpu/entry are kernel virtual.
 * The caller supplies a valid root, aligned stack, initialized cpu_info,
 * and a nonreturning entry callback taking cpu_info as its first argument.
 */
struct loongarch_secondary {
    unsigned long pgdh, refill, exception, stack, cpu, entry;
};
#define SECONDARY_ASSERT(field, offset) \
    _Static_assert(__builtin_offsetof(struct loongarch_secondary, field) == \
        offset, "secondary assembly offset")
SECONDARY_ASSERT(pgdh, SECONDARY_PGDH);
SECONDARY_ASSERT(refill, SECONDARY_REFILL);
SECONDARY_ASSERT(exception, SECONDARY_EXCEPTION);
SECONDARY_ASSERT(stack, SECONDARY_STACK);
SECONDARY_ASSERT(cpu, SECONDARY_CPU);
SECONDARY_ASSERT(entry, SECONDARY_ENTRY);
#undef SECONDARY_ASSERT
void loongarch_secondary_entry(void);
struct cpu_info;
void loongarch_secondary_start(struct cpu_info *,
    void (*)(struct cpu_info *));
void loongarch_secondary_boot(unsigned int);
#endif
#endif
