// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>

typedef struct { uint64_t k0, k1; } PacKey;
typedef struct { PacKey a, b; } PacKeys;
typedef enum { PAC_UNKNOWN, PAC_HANDLED, PAC_INVALID } PacResult;

static inline uint64_t pac_rot(uint64_t v, unsigned n) { return (v << n) | (v >> (64 - n)); }

typedef struct { uint64_t a, b, c, d; } SipState;
static inline void sip_round(SipState* s) {
    s->a += s->b; s->b = pac_rot(s->b, 13) ^ s->a; s->a = pac_rot(s->a, 32);
    s->c += s->d; s->d = pac_rot(s->d, 16) ^ s->c;
    s->a += s->d; s->d = pac_rot(s->d, 21) ^ s->a;
    s->c += s->b; s->b = pac_rot(s->b, 17) ^ s->c; s->c = pac_rot(s->c, 32);
}

// SipHash-2-4 over the three little-endian context words (24 bytes).
static inline uint64_t pac_mac(PacKey key, uint64_t address, uint64_t sp, uint64_t site) {
    SipState s = {key.k0 ^ UINT64_C(0x736f6d6570736575), key.k1 ^ UINT64_C(0x646f72616e646f6d),
                  key.k0 ^ UINT64_C(0x6c7967656e657261), key.k1 ^ UINT64_C(0x7465646279746573)};
    uint64_t words[] = {address, sp, site, UINT64_C(24) << 56};
    for (unsigned i = 0; i < 4; ++i) {
        s.d ^= words[i];
        sip_round(&s); sip_round(&s);
        s.a ^= words[i];
    }
    s.c ^= 255;
    for (unsigned i = 0; i < 4; ++i) sip_round(&s);
    return s.a ^ s.b ^ s.c ^ s.d;
}

// Software-only LR representation for this guest's lower 36-bit VA space.
// Never commit either register on invalid input or authentication failure.
static inline PacResult pac_lr_step(const PacKeys* keys, uint32_t op, uint64_t sp,
                                    uint64_t* pc, uint64_t* lr) {
    const uint64_t mask = (UINT64_C(1) << 36) - 1;
    const uint32_t form = op & 0xffe0001fu;
    int sign = op == 0xdac1a3fe || op == 0xdac1a7fe;
    int ret = form == 0x5500001f || form == 0x5520001f;
    int auth = form == 0xf380001f || form == 0xf3a0001f;
    if (!sign && !auth && !ret) return PAC_UNKNOWN;
    uint64_t address = *lr & mask;
    uint64_t delta = sign ? 0 : ((op >> 5) & 0xffffu) * UINT64_C(4);
    if ((*pc & 3) || *pc > mask || *pc < delta || (address & 3) ||
        address < UINT64_C(0x100000000) || (sign && address != *lr)) return PAC_INVALID;
    PacKey key = (sign ? op == 0xdac1a7fe : (op & 0x00200000) != 0) ? keys->b : keys->a;
    uint64_t signed_lr = address | (pac_mac(key, address, sp, *pc - delta) << 36);
    if (!sign && *lr != signed_lr) return PAC_INVALID;
    if (!ret) *lr = sign ? signed_lr : address;
    *pc = ret ? address : *pc + 4;
    return PAC_HANDLED;
}
