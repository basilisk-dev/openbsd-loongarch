//===-- LoongArchReturnProtectorLowering.h -----------------------*- C++ -*-===//
// Part of the LLVM Project, under the Apache License v2.0 with LLVM Exceptions.
// See https://llvm.org/LICENSE.txt for license information.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

#ifndef LLVM_LIB_TARGET_LOONGARCH_LOONGARCHRETURNPROTECTORLOWERING_H
#define LLVM_LIB_TARGET_LOONGARCH_LOONGARCHRETURNPROTECTORLOWERING_H

#include "llvm/CodeGen/ReturnProtectorLowering.h"

namespace llvm {
class LoongArchReturnProtectorLowering : public ReturnProtectorLowering {
public:
  void insertReturnProtectorPrologue(MachineFunction &MF, MachineBasicBlock &MBB,
                                    GlobalVariable *Cookie) const override;
  void insertReturnProtectorEpilogue(MachineFunction &MF, MachineInstr &MI,
                                    GlobalVariable *Cookie) const override;
  bool opcodeIsReturn(unsigned Opcode) const override;
  void fillTempRegisters(MachineFunction &MF,
                         std::vector<unsigned> &TempRegs) const override;
};
} // namespace llvm

#endif
