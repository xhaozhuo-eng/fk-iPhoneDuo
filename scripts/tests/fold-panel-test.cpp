#include "../../kernel/fold_panel.h"
#include <cassert>
int main() {
  uint32_t words[] = {1, 1, 180, 0};
  assert(fold_valid(words));
  for (int field = 0; field < 4; ++field) {
    ++words[field];
    assert(!fold_valid(words));
    --words[field];
  }
  auto cover = fold_metrics(0), inner = fold_metrics(1);
  assert(cover.width == 1398 && cover.height == 2034 && cover.ppi == 460);
  assert(inner.width == 1878 && inner.height == 2670 && inner.ppi == 430);
}
