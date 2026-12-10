// SPDX-License-Identifier: GPL-3.0-or-later
#include "../../kernel/pac_lr.h"
#include <assert.h>
int main(void) {
    PacKeys keys = {{0,1}, {0x0706050403020100,0x0f0e0d0c0b0a0908}};
    assert(pac_mac(keys.b, 0x0706050403020100, 0x0f0e0d0c0b0a0908, 0x1716151413121110)
           == UINT64_C(0xb8ad50c6f649af94));
    for (int b = 0; b < 2; b++) {
        uint64_t site = 0x1845f3bcc, target = 0x184200004, sp = 0x502035aa0;
        uint64_t pc = site, lr = target;
        assert(pac_lr_step(&keys, b ? 0xdac1a7fe : 0xdac1a3fe, sp, &pc, &lr) == PAC_HANDLED);
        uint64_t signed_lr = lr;
        uint32_t ret = b ? 0x5520003f : 0x5500003f;
        for (int bad = 0; bad < 5; ++bad) {
            pc = site + (bad == 3 ? 8 : 4);
            lr = signed_lr ^ (bad == 0 ? 4 : bad == 1 ? UINT64_C(1)<<44 : 0);
            uint64_t before_pc = pc, before_lr = lr;
            assert(pac_lr_step(&keys, ret ^ (bad == 4 ? 1u<<21 : 0), sp + (bad == 2 ? 16 : 0),
                               &pc, &lr) == PAC_INVALID);
            assert(pc == before_pc && lr == before_lr);
        }
        pc = site + 4; lr = signed_lr;
        assert(pac_lr_step(&keys, ret, sp, &pc, &lr) == PAC_HANDLED && pc == target);
        pc = site + 8;
        assert(pac_lr_step(&keys, b ? 0xf3a0005f : 0xf380005f, sp, &pc, &lr) == PAC_HANDLED);
        assert(pc == site + 12 && lr == target);
        assert(pac_lr_step(&keys, 0, sp, &pc, &lr) == PAC_UNKNOWN);
    }
}
