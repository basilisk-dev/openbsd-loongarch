//===-- LoongArchReturnProtectorLowering.cpp --------------------------------===//
// Part of the LLVM Project, under the Apache License v2.0 with LLVM Exceptions.
// See https://llvm.org/LICENSE.txt for license information.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

#include "LoongArchReturnProtectorLowering.h"
#include "LoongArchInstrInfo.h"
#include "LoongArchSubtarget.h"
#include "MCTargetDesc/LoongArchBaseInfo.h"
#include "llvm/CodeGen/MachineFrameInfo.h"
#include "llvm/CodeGen/MachineFunction.h"
#include "llvm/CodeGen/MachineInstrBuilder.h"
#include "llvm/IR/GlobalVariable.h"

using namespace llvm;

static void loadCookie(MachineBasicBlock &MBB,
                       MachineBasicBlock::instr_iterator MI,
                       const DebugLoc &DL, const TargetInstrInfo *TII,
                       unsigned Reg, GlobalVariable *Cookie) {
  BuildMI(MBB, MI, DL, TII->get(LoongArch::PCALAU12I), Reg)
      .addGlobalAddress(Cookie, 0, LoongArchII::MO_PCREL_HI);
  BuildMI(MBB, MI, DL, TII->get(LoongArch::LD_D), Reg)
      .addReg(Reg)
      .addGlobalAddress(Cookie, 0, LoongArchII::MO_PCREL_LO);
}

void LoongArchReturnProtectorLowering::insertReturnProtectorPrologue(
    MachineFunction &MF, MachineBasicBlock &MBB, GlobalVariable *Cookie) const {
  auto MI = MBB.instr_begin();
  DebugLoc DL = MBB.findDebugLoc(MI);
  const TargetInstrInfo *TII = MF.getSubtarget().getInstrInfo();
  unsigned Reg = MF.getFrameInfo().getReturnProtectorRegister();
  loadCookie(MBB, MI, DL, TII, Reg, Cookie);
  BuildMI(MBB, MI, DL, TII->get(LoongArch::XOR), Reg)
      .addReg(Reg).addReg(LoongArch::R1);
}

void LoongArchReturnProtectorLowering::insertReturnProtectorEpilogue(
    MachineFunction &MF, MachineInstr &MI, GlobalVariable *Cookie) const {
  MachineBasicBlock &MBB = *MI.getParent();
  DebugLoc DL = MI.getDebugLoc();
  const TargetInstrInfo *TII = MF.getSubtarget().getInstrInfo();
  unsigned Reg = MF.getFrameInfo().getReturnProtectorRegister();
  // t0 is a caller-saved temporary, distinct from integer/FP result registers
  // and from every candidate cookie register. The return address is in ra.
  MBB.addLiveIn(LoongArch::R12);
  BuildMI(MBB, MI, DL, TII->get(LoongArch::XOR), Reg)
      .addReg(Reg).addReg(LoongArch::R1);
  loadCookie(MBB, MI.getIterator(), DL, TII, LoongArch::R12, Cookie);
  BuildMI(MBB, MI, DL, TII->get(LoongArch::RETGUARD_JMP_TRAP))
      .addReg(Reg).addReg(LoongArch::R12);
}

bool LoongArchReturnProtectorLowering::opcodeIsReturn(unsigned Opcode) const {
  return Opcode == LoongArch::PseudoRET;
}

void LoongArchReturnProtectorLowering::fillTempRegisters(
    MachineFunction &MF, std::vector<unsigned> &TempRegs) const {
  const TargetRegisterInfo *TRI = MF.getSubtarget().getRegisterInfo();
  BitVector Reserved = TRI->getReservedRegs(MF);
  const MCPhysReg *Saved = TRI->getCalleeSavedRegs(&MF);
  // The epilogue needs t0; do not override an explicit reservation.
  if (Reserved.test(LoongArch::R12))
    return;
  // PreserveMost saves some ordinary temporaries. Never borrow those, even
  // when their incoming values are not otherwise used by the function.
  for (unsigned Reg : {LoongArch::R20, LoongArch::R19, LoongArch::R18,
                       LoongArch::R17, LoongArch::R16, LoongArch::R15,
                       LoongArch::R14, LoongArch::R13}) {
    bool CalleeSaved = false;
    for (const MCPhysReg *CS = Saved; *CS; ++CS)
      CalleeSaved |= *CS == Reg;
    if (!CalleeSaved && !Reserved.test(Reg))
      TempRegs.push_back(Reg);
  }
}
