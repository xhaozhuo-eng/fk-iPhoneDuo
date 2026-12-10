// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <atomic>
#include "fold_panel.h"

// Low two bits are 0 (stock), 1 (cover), 2 (inner). A round trip gets a new serial.
struct FoldState {
  explicit FoldState(int panel) : value(panel + 1) {}
  std::atomic<uint32_t> value;
  static int panel(uint32_t snapshot) { return static_cast<int>(snapshot & 3) - 1; }
  bool publish(int next) {
    auto previous = value.load();
    while (panel(previous) != next) {
      auto updated = ((previous & ~3u) + 4) | static_cast<unsigned>(next + 1);
      if (value.compare_exchange_weak(previous, updated)) return true;
    }
    return false;
  }
};
