// SPDX-License-Identifier: GPL-3.0-or-later

// Guest paths: the guest's "/" is the rootfs directory on the host. Symbolic links are
// resolved here, component by component, so that absolute link targets stay inside the
// root (the firmware has many: /var -> private/var, /System/Cryptexes/OS -> ...).
#pragma once
#include <cstddef>

namespace idroid::path {

inline constexpr size_t kMax = 4096;

void set_private_root_fd(int fd, int home);
int open_private_disk(int flags);
int open_cache(const char* host, bool directory);
void set_root(const char* host_root);
const char* root();
size_t root_len();
// The host directory of this boot's shared memory files (POSIX shared memory and
// semaphores, IOSurfaces, memory entries): .ikernel-shm beside the root, where the guest
// cannot list or clean it. A boot empties it. set_shm_fd puts it in another directory
// (--scratch), so that a program can run beside a system booted on the same root.
inline constexpr int kShmFd = 999;
void set_shm_fd(int fd);
const char* shm_dir();
// The guest's working directory (a resolved guest path).
const char* cwd();
// Changes the working directory; returns 0 or a Darwin errno.
int chdir(const char* guest);

// Resolves a guest path (relative to cwd or dirfd_guest_path if not null) to a host path.
// follow_last: resolve a symbolic link in the last component. Returns 0 or a Darwin
// errno (ELOOP, ENAMETOOLONG). A missing component is not an error here: the host call
// on the result reports it.
int resolve(const char* guest, bool follow_last, char* host_out, char* guest_out = nullptr,
            const char* base_guest = nullptr);

}  // namespace idroid::path
