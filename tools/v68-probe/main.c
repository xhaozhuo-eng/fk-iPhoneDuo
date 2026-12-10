// SPDX-License-Identifier: GPL-3.0-or-later
#include <limits.h>
#include <asm/hwcap.h>
#include <sys/auxv.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

extern int idroid_x1_return(void);

int main(int argc, char **argv) {
    char here[PATH_MAX], path[PATH_MAX], allowed[PATH_MAX];
    snprintf(path, sizeof path, "/data/user/%u/dev.idroid.panel/files/guests/v68ap-19,4",
             (unsigned)getuid() / 100000);
    if (argc != 2 || strcmp(argv[1], "--check-x1-return") || !getcwd(here, sizeof here)
        || !realpath(path, allowed) || strcmp(allowed, path) || strcmp(here, allowed)) return 2;
    unsigned long caps = getauxval(AT_HWCAP);
    fprintf(stderr, "address PAC=%d generic PAC=%d\n",
            !!(caps & HWCAP_PACA), !!(caps & HWCAP_PACG));
    pid_t child = fork();
    if (child == 0) {
        struct rlimit limit = {0, 0};
        if (setrlimit(RLIMIT_CORE, &limit) != 0) _exit(2);
        _exit(idroid_x1_return() == 37 ? 0 : 1);
    }
    int result;
    if (child < 0 || waitpid(child, &result, 0) < 0) return 2;
    if (WIFSIGNALED(result)) fprintf(stderr, "x1 probe signal %d\n", WTERMSIG(result));
    return WIFEXITED(result) ? WEXITSTATUS(result) : 1;
}
