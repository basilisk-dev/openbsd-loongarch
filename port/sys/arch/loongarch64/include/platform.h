/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_PLATFORM_H_
#define _MACHINE_PLATFORM_H_

/* Initial QEMU virt platform; firmware discovery must replace fixed addresses
 * before supporting other LoongArch machines. */
void loongarch_virt_reset(void);
void loongarch_virt_powerdown(void);

#endif
