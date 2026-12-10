# SPDX-License-Identifier: GPL-3.0-or-later

# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy"]
# ///
"""Count instructions in a dyld shared cache's executable mappings that need CPU
features beyond Armv8.0, or that a native-execution host must rewrite.

Scans every executable mapping of every subcache file. Data inside executable
mappings (strings, constants) can match a mask by chance; with 20+ fixed bits that
is a few hundred words in a few GB, so counts are approximate in their last digits.

usage: uv run fw/isa_census.py CACHE_DIR
"""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

import numpy as np

# name: (mask, value, what a native Armv8.0 host must do)
CLASSES = {
    "LSE ld<op>/swp":      (0x3F208C00, 0x38200000, "needs LSE (v8.1)"),
    "LSE cas":             (0x3FA07C00, 0x08A07C00, "needs LSE (v8.1)"),
    "LSE casp":            (0xBFA07C00, 0x08207C00, "needs LSE (v8.1)"),
    "ldapr":               (0x3FFFFC00, 0x38BFC000, "v8.3, 1:1 -> ldar"),
    "ldapur/stlur":        (0x3F200C00, 0x19000000, "v8.4"),
    "pac/aut/xpac (dp1)":  (0xFFFFC000, 0xDAC10000, "v8.3, 1:1 -> nop"),
    "pacga":               (0xFFE0FC00, 0x9AC03000, "v8.3, 1:1 -> eor"),
    "br/blr/ret *A*":      (0xFE9FF800, 0xD61F0800, "v8.3, 1:1 -> br/blr/ret"),
    "ldraa/ldrab":         (0xFF200400, 0xF8200400, "v8.3, ldr if offset fits"),
    "fjcvtzs":             (0xFFFFFC00, 0x1E7E0000, "v8.3, multi-instruction"),
    "fp16 scalar (approx)":(0xFF200000, 0x1EE00000, "v8.2 FP16"),
    "sdot/udot vector":    (0xBFA0FC00, 0x0E809400, "v8.2 DotProd"),
    "mrs tpidrro_el0":     (0xFFFFFFE0, 0xD53BD060, "1:1 rewrite (Linux keeps 0)"),
    "svc #0x80":           (0xFFFFFFFF, 0xD4001001, "trap (seccomp) or rewrite"),
    "hint pac (paciasp..)":(0xFFFFFD1F, 0xD503211F, "nop on v8.0: free"),
}
MRS_MASK, MRS_VAL = 0xFFF00000, 0xD5300000  # mrs Xt, S3_op1_Cn_Cm_op2


def mappings(path: Path):
    with path.open("rb") as f:
        hdr = f.read(0x200)
        if not hdr.startswith(b"dyld_v1"):
            return []
        off, count = struct.unpack_from("<II", hdr, 0x10)
        f.seek(off)
        out = []
        for _ in range(count):
            addr, size, foff, maxp, initp = struct.unpack("<QQQII", f.read(32))
            out.append((addr, size, foff, maxp, initp))
        return out


def main(cache_dir: str) -> None:
    files = sorted(p for p in Path(cache_dir).glob("dyld_shared_cache_arm64e*")
                   if p.suffix not in (".atlas", ".symbols", ".map"))
    totals = {k: 0 for k in CLASSES}
    sysregs: dict[int, int] = {}
    words_total = 0
    for p in files:
        for addr, size, foff, maxp, initp in mappings(p):
            if not (initp & 4):  # VM_PROT_EXECUTE
                continue
            words = np.fromfile(p, dtype="<u4", count=size // 4, offset=foff)
            words_total += words.size
            for name, (mask, val, _) in CLASSES.items():
                totals[name] += int(np.count_nonzero((words & mask) == val))
            mrs = words[(words & MRS_MASK) == MRS_VAL]
            regs, counts = np.unique(mrs & 0xFFFFFFE0, return_counts=True)
            for r, c in zip(regs.tolist(), counts.tolist()):
                sysregs[r] = sysregs.get(r, 0) + c
    print(f"executable words scanned: {words_total:,} ({words_total * 4 / 2**30:.2f} GiB)\n")
    print(f"{'class':24} {'count':>12}  host action")
    for name, (_, _, action) in CLASSES.items():
        print(f"{name:24} {totals[name]:>12,}  {action}")
    print("\nmrs system registers (op0=3), by count:")
    for r, c in sorted(sysregs.items(), key=lambda x: -x[1])[:25]:
        op1, crn, crm, op2 = (r >> 16) & 7, (r >> 12) & 15, (r >> 8) & 15, (r >> 5) & 7
        print(f"  S3_{op1}_C{crn}_C{crm}_{op2:<3} {c:>10,}")


def extension_census(directory, table):
    """Count mask candidates once per family. More specific aliases win ties."""
    raw = table.read_bytes()
    pattern = r'^\s*(\w+)_INSNC?\s*\(\s*"([^"]+)"\s*,\s*(0x[0-9a-fA-F]+)\s*,\s*(0x[0-9a-fA-F]+)'
    rules = set()
    for macro, name, value, mask in re.findall(pattern, raw.decode(), re.M):
        if 'SME' in macro:
            family = 'SME2' if 'SME2' in macro else 'SME'
            if 'SVE' in macro:
                family = 'shared SVE/' + family
        elif macro.startswith('CPA') or macro == 'PAUTH_LR':
            family = macro
        else:
            continue
        rules.add((family, name, int(value, 16), int(mask, 16)))
    families = sorted({rule[0] for rule in rules})
    if not {'CPA', 'PAUTH_LR', 'SME', 'SME2'} <= set(families):
        raise ValueError('incomplete opcode table')
    counts = {family: {} for family in families}
    samples = {family: {} for family in families}
    buckets = {}
    for family, name, value, mask in sorted(rules, key=lambda r: (-r[3].bit_count(), r)):
        for prefix in range(256):
            if prefix & (mask >> 24) == value >> 24:
                buckets.setdefault(prefix, {}).setdefault(family, []).append((name, value, mask))
    files = sorted(p for p in directory.glob('dyld_shared_cache_arm64e_x1*')
                   if p.suffix not in ('.symbols', '.atlas', '.map'))
    scanned = {}
    for path in files:
        scanned[path.name] = 0
        for _, size, offset, _, prot in mappings(path):
            if not prot & 4:
                continue
            if size % 4 or offset + size > path.stat().st_size:
                raise ValueError(f'invalid executable mapping in {path}')
            for i in range(0, size, 4 << 20):
                n = min(size - i, 4 << 20) // 4
                words = np.fromfile(path, dtype='<u4', offset=offset + i, count=n)
                prefixes = words >> 24
                scanned[path.name] += len(words)
                for prefix, groups in buckets.items():
                    block = words[prefixes == prefix]
                    if not len(block):
                        continue
                    for family, entries in groups.items():
                        used = np.zeros(len(block), dtype=bool)
                        for name, value, mask in entries:
                            match = ((block & mask) == value) & ~used
                            hits = int(np.count_nonzero(match))
                            if hits:
                                used |= match
                                counts[family][name] = counts[family].get(name, 0) + hits
                                if name not in samples[family]:
                                    samples[family][name] = hex(int(block[match.argmax()]))
    if not sum(scanned.values()):
        raise ValueError('no executable cache mappings found')
    return dict(table_sha256=hashlib.sha256(raw).hexdigest(), rules=len(rules),
                executable_words=scanned, mask_candidates=counts, sample_words=samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache_dir", type=Path)
    parser.add_argument("--opcode-table", type=Path, help="GNU binutils opcodes/aarch64-tbl.h")
    args = parser.parse_args()
    if args.opcode_table:
        print(json.dumps(extension_census(args.cache_dir, args.opcode_table), indent=2))
    else:
        main(args.cache_dir)
