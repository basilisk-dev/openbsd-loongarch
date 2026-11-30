/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _LOCORE
#define _LOCORE
#endif
#include "fpu.h"
#include "loongarchreg.h"
/* Caller disables interrupts and enables supported FP/vector extensions.
 * Kernel C uses neither FP nor vectors. Scalar lanes retain their ABI offsets.
 */
.text
.globl loongarch_fp_save
.type loongarch_fp_save, @function
loongarch_fp_save:
    fst.d $f0, $a0, 0
    fst.d $f1, $a0, 8
    fst.d $f2, $a0, 16
    fst.d $f3, $a0, 24
    fst.d $f4, $a0, 32
    fst.d $f5, $a0, 40
    fst.d $f6, $a0, 48
    fst.d $f7, $a0, 56
    fst.d $f8, $a0, 64
    fst.d $f9, $a0, 72
    fst.d $f10, $a0, 80
    fst.d $f11, $a0, 88
    fst.d $f12, $a0, 96
    fst.d $f13, $a0, 104
    fst.d $f14, $a0, 112
    fst.d $f15, $a0, 120
    fst.d $f16, $a0, 128
    fst.d $f17, $a0, 136
    fst.d $f18, $a0, 144
    fst.d $f19, $a0, 152
    fst.d $f20, $a0, 160
    fst.d $f21, $a0, 168
    fst.d $f22, $a0, 176
    fst.d $f23, $a0, 184
    fst.d $f24, $a0, 192
    fst.d $f25, $a0, 200
    fst.d $f26, $a0, 208
    fst.d $f27, $a0, 216
    fst.d $f28, $a0, 224
    fst.d $f29, $a0, 232
    fst.d $f30, $a0, 240
    fst.d $f31, $a0, 248
    movcf2gr $t0, $fcc0
    st.b $t0, $a0, FP_FCC+0
    movcf2gr $t0, $fcc1
    st.b $t0, $a0, FP_FCC+1
    movcf2gr $t0, $fcc2
    st.b $t0, $a0, FP_FCC+2
    movcf2gr $t0, $fcc3
    st.b $t0, $a0, FP_FCC+3
    movcf2gr $t0, $fcc4
    st.b $t0, $a0, FP_FCC+4
    movcf2gr $t0, $fcc5
    st.b $t0, $a0, FP_FCC+5
    movcf2gr $t0, $fcc6
    st.b $t0, $a0, FP_FCC+6
    movcf2gr $t0, $fcc7
    st.b $t0, $a0, FP_FCC+7
    movfcsr2gr $t0, $fcsr0
    st.w $t0, $a0, FP_FCSR
    st.w $zero, $a0, FP_PAD
    addi.d $a1, $a0, FP_UPPER
    csrrd $t0, LA_CSR_EUEN
    andi $t1, $t0, LA_EUEN_ASXE
    bnez $t1, .Llasx_save
    andi $t1, $t0, LA_EUEN_SXE
    beqz $t1, .Lscalar_save
    .irp reg,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    vstelm.d $vr\reg, $a1, 24*\reg, 1
    st.d $zero, $a1, 24*\reg+8
    st.d $zero, $a1, 24*\reg+16
    .endr
    ret
.Llasx_save:
    .irp reg,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    xvstelm.d $xr\reg, $a1, 24*\reg+0, 1
    xvstelm.d $xr\reg, $a1, 24*\reg+8, 2
    xvstelm.d $xr\reg, $a1, 24*\reg+16, 3
    .endr
    ret
.Lscalar_save:
    .irp reg,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    st.d $zero, $a1, 24*\reg
    st.d $zero, $a1, 24*\reg+8
    st.d $zero, $a1, 24*\reg+16
    .endr
    ret
.size loongarch_fp_save, .-loongarch_fp_save
.globl loongarch_fp_load
.type loongarch_fp_load, @function
loongarch_fp_load:
    fld.d $f0, $a0, 0
    fld.d $f1, $a0, 8
    fld.d $f2, $a0, 16
    fld.d $f3, $a0, 24
    fld.d $f4, $a0, 32
    fld.d $f5, $a0, 40
    fld.d $f6, $a0, 48
    fld.d $f7, $a0, 56
    fld.d $f8, $a0, 64
    fld.d $f9, $a0, 72
    fld.d $f10, $a0, 80
    fld.d $f11, $a0, 88
    fld.d $f12, $a0, 96
    fld.d $f13, $a0, 104
    fld.d $f14, $a0, 112
    fld.d $f15, $a0, 120
    fld.d $f16, $a0, 128
    fld.d $f17, $a0, 136
    fld.d $f18, $a0, 144
    fld.d $f19, $a0, 152
    fld.d $f20, $a0, 160
    fld.d $f21, $a0, 168
    fld.d $f22, $a0, 176
    fld.d $f23, $a0, 184
    fld.d $f24, $a0, 192
    fld.d $f25, $a0, 200
    fld.d $f26, $a0, 208
    fld.d $f27, $a0, 216
    fld.d $f28, $a0, 224
    fld.d $f29, $a0, 232
    fld.d $f30, $a0, 240
    fld.d $f31, $a0, 248
    ld.bu $t0, $a0, FP_FCC+0
    movgr2cf $fcc0, $t0
    ld.bu $t0, $a0, FP_FCC+1
    movgr2cf $fcc1, $t0
    ld.bu $t0, $a0, FP_FCC+2
    movgr2cf $fcc2, $t0
    ld.bu $t0, $a0, FP_FCC+3
    movgr2cf $fcc3, $t0
    ld.bu $t0, $a0, FP_FCC+4
    movgr2cf $fcc4, $t0
    ld.bu $t0, $a0, FP_FCC+5
    movgr2cf $fcc5, $t0
    ld.bu $t0, $a0, FP_FCC+6
    movgr2cf $fcc6, $t0
    ld.bu $t0, $a0, FP_FCC+7
    movgr2cf $fcc7, $t0
    ld.w $t0, $a0, FP_FCSR
    movgr2fcsr $fcsr0, $t0
    addi.d $a1, $a0, FP_UPPER
    csrrd $t0, LA_CSR_EUEN
    andi $t1, $t0, LA_EUEN_ASXE
    bnez $t1, .Llasx_load
    andi $t1, $t0, LA_EUEN_SXE
    beqz $t1, .Lscalar_load
    .irp reg,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    ld.d $t0, $a1, 24*\reg
    vinsgr2vr.d $vr\reg, $t0, 1
    .endr
    ret
.Llasx_load:
    .irp reg,0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    ld.d $t0, $a1, 24*\reg+0
    xvinsgr2vr.d $xr\reg, $t0, 1
    ld.d $t0, $a1, 24*\reg+8
    xvinsgr2vr.d $xr\reg, $t0, 2
    ld.d $t0, $a1, 24*\reg+16
    xvinsgr2vr.d $xr\reg, $t0, 3
    .endr
    ret
.Lscalar_load:
    ret
.size loongarch_fp_load, .-loongarch_fp_load
