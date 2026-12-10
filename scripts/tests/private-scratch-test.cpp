#include "../../kernel/private_scratch.h"
#include <cassert>
#include <filesystem>
#include <string>
int main() {
  char temp[] = "/tmp/idroid-scratch-XXXXXX";
  assert(mkdtemp(temp));
  namespace fs = std::filesystem;
  fs::path dir(temp), home = dir / "files", root = home / "root", scratch = home / "scratch";
  fs::create_directories(root);
  fs::create_directory(scratch);
  int fd = open_private_shm(root.c_str(), scratch.c_str());
  assert(fd >= 0);
  close(fd);
  assert(open_private_shm(root.c_str(), dir.c_str()) < 0);
  fs::remove(scratch / ".ikernel-shm");
  fs::create_directory_symlink(dir, scratch / ".ikernel-shm");
  assert(open_private_shm(root.c_str(), scratch.c_str()) < 0);
  fs::remove_all(dir);
}
