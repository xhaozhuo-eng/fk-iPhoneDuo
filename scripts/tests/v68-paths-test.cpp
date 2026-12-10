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

  assert(private_disk("/dev/disk0s1") && private_disk("/dev/rdisk0s1"));
  assert(!private_disk("/dev/disk0") && !private_disk("/dev/block/disk0s1"));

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
  fs::create_directories(base / "root/disks");
  std::ofstream(base / "root/disks/disk0s1") << "disk";
  fd = open_beneath(root, "disks/disk0s1", false, O_RDWR);
  assert(fd >= 0 && write(fd, "X", 1) == 1);
  close(fd);
  fs::remove(base / "root/disks/disk0s1");
  fs::create_symlink(base / "root/cache/member", base / "root/disks/disk0s1");
  assert(open_beneath(root, "disks/disk0s1", false, O_RDWR) < 0);
  close(root);
  fs::remove_all(base);
}
