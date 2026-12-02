/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_LOONGARCHREG_H_
#define _MACHINE_LOONGARCHREG_H_

/* LoongArch Reference Manual, Volume 1, control and status registers. */
#define LA_CSR_CRMD      0x000
#define LA_CSR_EUEN      0x002
#define LA_EUEN_FPE      0x001
#define LA_EUEN_SXE      0x002
#define LA_EUEN_ASXE     0x004
#define LA_CPUCFG2_LSX   0x040
#define LA_CPUCFG2_LASX  0x080
#define LA_CSR_PRMD      0x001
#define LA_CSR_ECFG      0x004
#define LA_CSR_ESTAT     0x005
#define LA_CSR_ERA       0x006
#define LA_CSR_BADV      0x007
#define LA_CSR_EENTRY    0x00c
#define LA_CSR_ASID      0x018
#define LA_CSR_PGDL      0x019
#define LA_CSR_PGDH      0x01a
#define LA_CSR_PGD       0x01b
#define LA_CSR_STLBPS    0x01e
#define LA_CSR_CPUID     0x020
#define LA_CSR_PRCFG1    0x021
#define LA_CSR_KSAVE0    0x030
#define LA_CSR_KSAVE1    0x031
#define LA_CSR_KSAVE2    0x032
#define LA_CSR_KSAVE3    0x033
#define LA_CSR_TCFG      0x041
#define LA_CSR_TVAL      0x042
#define LA_CSR_TICLR     0x044
#define LA_CSR_TLBRENTRY 0x088
#define LA_CSR_TLBRBADV  0x089
#define LA_CSR_TLBRERA   0x08a
#define LA_CSR_TLBRSAVE  0x08b
#define LA_CSR_TLBRELO0  0x08c
#define LA_CSR_TLBRELO1  0x08d
#define LA_CSR_TLBREHI   0x08e
#define LA_CSR_DMW0      0x180
#define LA_CSR_DMW1      0x181
#define LA_CSR_DMW2      0x182
#define LA_CSR_DMW3      0x183

#define LA_CRMD_PLV      0x3
#define LA_CRMD_IE       0x4
#define LA_CRMD_DA       0x8
#define LA_CRMD_PG       0x10
#define LA_PRMD_PPLV     0x3
#define LA_PRMD_PIE      0x4
#define LA_ESTAT_TIMER   0x800
#define LA_ESTAT_ECODE_SHIFT 16
#define LA_ESTAT_ECODE_MASK  0x3f
#define LA_ESTAT_ESUBCODE_SHIFT 22
#define LA_ESTAT_ESUBCODE_MASK  0x1ff
#define LA_ECODE_PIL      1
#define LA_ECODE_PIS      2
#define LA_ECODE_PIF      3
#define LA_ECODE_PME      4
#define LA_ECODE_PNR      5
#define LA_ECODE_PNX      6
#define LA_ECODE_PPI      7
#define LA_ECODE_ADE      8
#define LA_ECODE_ALE      9
#define LA_ESUBCODE_ADEM  1
#define LA_ECODE_SYS     11
#define LA_ECODE_BRK     12
#define LA_ECODE_FPD     15
#define LA_ECODE_SXD     16
#define LA_ECODE_ASXD    17
#define LA_ECODE_FPE     18
#define LA_ECODE_IPE     14
#define LA_TCFG_EN       0x1
#define LA_TCFG_PERIODIC 0x2
#define LA_TICLR_CLR     0x1

#endif
