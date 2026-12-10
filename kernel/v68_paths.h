// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <fcntl.h>
#include <string>
#include <string_view>
#include <sys/stat.h>
#include <unistd.h>

namespace idroid::v68 {
inline bool allowed_device(std::string_view name) {
  return name == "/dev/null" || name == "/dev/zero" ||
         name == "/dev/random" || name == "/dev/urandom";
}

inline bool private_disk(std::string_view name) {
  return name == "/dev/disk0s1" || name == "/dev/rdisk0s1";
}

// Walk a relative path from a trusted descriptor. Each component is pinned
// before walking the next one, including the file used by mmap.
inline int open_beneath(int base, std::string_view path, bool directory, int access = O_RDONLY) {
  int fd = dup(base);
  while (fd >= 0) {
    auto end = path.find('/');
    std::string part(path.substr(0, end));
    if (part.empty() || part == "." || part == "..") { close(fd); return -1; }
    bool last = end == path.npos;
    int flags = (last && !directory ? access : O_RDONLY) | O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK;
    if (!last || directory) flags |= O_DIRECTORY;
    int next = openat(fd, part.c_str(), flags);
    close(fd);
    fd = next;
    if (last) {
      struct stat st{};
      if (fd >= 0 && !directory && (fstat(fd, &st) || !S_ISREG(st.st_mode))) {
        close(fd);
        return -1;
      }
      return fd;
    }
    path.remove_prefix(end + 1);
  }
  return -1;
}
}
