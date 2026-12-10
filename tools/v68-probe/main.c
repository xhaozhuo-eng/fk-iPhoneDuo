// SPDX-License-Identifier: GPL-3.0-or-later
#include "../../kernel/pac_lr.h"
#include <limits.h>
#include <sys/random.h>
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
    fprintf(stderr, "AT_HWCAP.PACA=%d AT_HWCAP.PACG=%d\n",
            !!(caps & HWCAP_PACA), !!(caps & HWCAP_PACG));
    FILE *cpu = fopen("/proc/cpuinfo", "r");
    char *line = NULL;
    size_t capacity = 0;
    int found = 0;
    while (cpu && getline(&line, &capacity, cpu) >= 0) {
        if (!strncmp(line, "Features", 8) && strchr(line, ':')) {
            fprintf(stderr, "cpuinfo.features=%s", strchr(line, ':') + 1);
            found = 1;
            break;
        }
    }
    if (!found) fprintf(stderr, "cpuinfo.features=unavailable\n");
    free(line);
    if (cpu) fclose(cpu);
    PacKeys keys;
    if (getrandom(&keys, sizeof keys, 0) != sizeof keys) return 2;
    uint64_t pc = 0x1845f3bcc, lr = 0x184200004, sp = 0x500010000;
    if (pac_lr_step(&keys, 0xdac1a7fe, sp, &pc, &lr) != PAC_HANDLED) return 1;
    uint64_t saved = lr;
    int rejects = pac_lr_step(&keys, 0x5520003f, sp + 16, &pc, &lr) == PAC_INVALID;
    int accepts = saved == lr && pac_lr_step(&keys, 0x5520003f, sp, &pc, &lr) == PAC_HANDLED &&
                  pc == 0x184200004;
    fprintf(stderr, "emulated.valid=%s emulated.wrong_sp=%s\n",
            accepts ? "pass" : "fail", rejects ? "rejected" : "accepted");
    if (!accepts || !rejects) return 1;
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
