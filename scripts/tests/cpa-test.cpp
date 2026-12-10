// SPDX-License-Identifier: GPL-3.0-or-later
#include "../../kernel/cpa.h"
#include <cassert>
int main() {
  uint64_t r[31]{};
  r[8] = 0x100000000; r[11] = 7;
  assert(emulate_low_cpa(0x9a0b2909, r) && r[9] == 0x10000001c);
  r[3] = 37; r[4] = 12;
  assert(emulate_low_cpa(0xda042063, r) && r[3] == 25);
  r[4] = 26;
  assert(!emulate_low_cpa(0xda042063, r) && r[3] == 25);
  r[8] = (UINT64_C(1) << 36) - 1;
  assert(!emulate_low_cpa(0x9a0b2909, r) && r[9] == 0x10000001c);
  assert(!emulate_low_cpa(0xd503201f, r));
  assert(!emulate_low_cpa(0x9a0b291f, r));
}
