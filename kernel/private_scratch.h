// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <fcntl.h>
#include <cstdio>
#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

// Open the scratch directory beneath the guest installation without following
// links. Pin the final directory while the guest uses /proc/self/fd/<fd>.
inline int open_private_shm(const char* root, const char* scratch) {
  char install[PATH_MAX], target[PATH_MAX];
  if (!realpath(root, install) || !realpath(scratch, target)) return -1;
  char* last = strrchr(install, '/');
  if (!last || last == install) return -1;
  *last = 0;
  size_t size = strlen(install);
  if (strncmp(install, target, size) || (target[size] && target[size] != '/')) return -1;
#ifdef __ANDROID__
  char files[PATH_MAX], trusted[PATH_MAX];
  snprintf(files, sizeof files, "/data/user/%u/dev.idroid.panel/files", static_cast<unsigned>(getuid()) / 100000);
  if (!realpath(files, trusted)) return -1;
  size_t n = strlen(trusted);
  if (strncmp(install, trusted, n) || (install[n] && install[n] != '/')) return -1;
#endif
  int parent = open(install, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
  char* suffix = target + size;
  char* state = nullptr;
  for (char* part = strtok_r(suffix, "/", &state); parent >= 0 && part; part = strtok_r(nullptr, "/", &state)) {
    int next = openat(parent, part, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    close(parent);
    parent = next;
  }
  if (parent < 0) return -1;
  mkdirat(parent, ".ikernel-shm", 0700);
  int shm = openat(parent, ".ikernel-shm", O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
  close(parent);
  return shm;
}
