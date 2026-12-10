// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>

// Scalar ADDPT/SUBPT only, for untagged low guest addresses. Decline register
// 31 and any arithmetic that could alter tag bits or wrap the address space.
template<class Word>
inline bool emulate_low_cpa(uint32_t op, Word* regs) {
  const uint32_t form = op & 0xffe0e000;
  if (form != 0x9a002000 && form != 0xda002000) return false;
  unsigned rd = op & 31, rn = (op >> 5) & 31, rm = (op >> 16) & 31;
  unsigned shift = (op >> 10) & 7;
  if (rd == 31 || rn == 31 || rm == 31) return false;
  constexpr uint64_t limit = (UINT64_C(1) << 36) - 1;
  uint64_t base = regs[rn], offset = regs[rm];
  if (base > limit || offset > (limit >> shift)) return false;
  offset <<= shift;
  if (form == 0xda002000) {
    if (offset > base) return false;
    regs[rd] = base - offset;
  } else {
    if (offset > limit - base) return false;
    regs[rd] = base + offset;
  }
  return true;
}
