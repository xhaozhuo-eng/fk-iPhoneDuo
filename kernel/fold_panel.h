// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>

// IDFL v1. The panel index, whole degrees and reserved word follow the version.
#define FOLD_MAGIC 0x4c464449u
static inline int fold_valid(const uint32_t *words) {
  return words[0] == 1 && words[1] <= 1 && words[2] <= 180 && words[3] == 0;
}
struct FoldMetrics { uint32_t width, height, ppi; };
static inline struct FoldMetrics fold_metrics(uint32_t inner) {
  if (inner) return (struct FoldMetrics){2670, 1878, 430};
  return (struct FoldMetrics){1398, 2034, 460};
}
