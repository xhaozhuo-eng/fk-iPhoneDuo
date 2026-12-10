#include "../../kernel/fold_panel.h"
#include "../../kernel/fold_state.h"
#include <cassert>
#include <new>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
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
  assert(inner.width == 2670 && inner.height == 1878 && inner.ppi == 430);
  void* mapping = mmap(nullptr, sizeof(FoldState), PROT_READ | PROT_WRITE, MAP_ANON | MAP_SHARED, -1, 0);
  assert(mapping != MAP_FAILED);
  auto* state = new(mapping) FoldState(1);
  int ready[2], changed[2];
  assert(pipe(ready) == 0 && pipe(changed) == 0);
  pid_t children[2];
  for (auto& pid : children) {
    pid = fork();
    assert(pid >= 0);
    if (pid == 0) {
      auto before = state->value.load();
      char byte = 0;
      assert(write(ready[1], &byte, 1) == 1 && read(changed[0], &byte, 1) == 1);
      auto after = state->value.load();
      assert(after != before && fold_metrics(FoldState::panel(before)).width == 2670);
      assert(fold_metrics(FoldState::panel(after)).width == 1398);
      _exit(0);
    }
  }
  char byte;
  for (int i = 0; i < 2; ++i) assert(read(ready[0], &byte, 1) == 1);
  assert(state->publish(0) && !state->publish(0));
  assert(write(changed[1], "xx", 2) == 2);
  for (auto pid : children) {
    int status;
    assert(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
  }
  assert(state->publish(1) && state->value.load() != 2);
}
