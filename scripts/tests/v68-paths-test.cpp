// SPDX-License-Identifier: GPL-3.0-or-later
#include "../../kernel/v68_paths.h"
#include <cassert>
#include <filesystem>
#include <fstream>

int main() {
  using namespace idroid::v68;
  namespace fs = std::filesystem;
  for (auto name : {"/dev/null", "/dev/zero", "/dev/random", "/dev/urandom"})
    assert(allowed_device(name));
  for (auto name : {"/dev/fd/2", "/dev/block/system", "/dev/nullx", "/dev/tty"})
    assert(!allowed_device(name));

  char tmp[] = "/tmp/v68-private-XXXXXX";
  assert(mkdtemp(tmp));
  fs::path base(tmp);
  fs::create_directories(base / "root/cache");
  std::ofstream(base / "root/cache/member") << "verified sample";
  fs::create_directory_symlink(base, base / "root/link");
  fs::create_symlink(base / "root/cache/member", base / "root/cache/alias");
  int root = open((base / "root").c_str(), O_RDONLY | O_DIRECTORY);
  assert(root >= 0);
  int fd = open_beneath(root, "cache/member", false);
  assert(fd >= 0);
  close(fd);
  for (auto path : {"cache/alias", "link/root/cache/member", "../root/cache/member", "/cache/member", "cache"})
    assert(open_beneath(root, path, false) < 0);
  close(root);
  fs::remove_all(base);
}
