// SPDX-License-Identifier: GPL-3.0-or-later
// Integration test for a Mac lacking FEAT_PAuth_LR. Exercise real SIGILL delivery.
#include "../../kernel/pac_lr.h"
#include <assert.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <unistd.h>

extern int pac_fixture(int corrupt);
__asm__(".text\n.align 2\n_pac_fixture:\n"
        ".long 0xdac1a7fe\n"  // pacibsppc
        "cbz w0, 1f\n"
        "eor x30, x30, #4\n"
        "1: mov w0, #37\n"
        ".long 0x5520009f\n");  // retabsppc, 16 bytes back
// The native signature has no signing-site modifier. The current PC-bound
// software verifier must reject it, even when the return address is intact.
extern int mixed_fixture(void);
__asm__(".text\n.align 2\n_mixed_fixture:\n"
        "pacibsp\n"
        "mov w0, #37\n"
        ".long 0x5520005f\n"); // retabsppc referencing the pacibsp site
extern int hardware_fixture(int corrupt);
__asm__(".text\n.align 2\n_hardware_fixture:\n"
        "pacibsp\n"
        "cbz w0, 1f\n"
        "eor x30, x30, #0x1000000000000\n"
        "1: mov w0, #37\n"
        "retab\n");
static PacKeys keys;
static volatile sig_atomic_t traps;
static void fault(int sig, siginfo_t* info, void* ctx) {
    (void)sig;
    (void)info;
    struct __darwin_arm_thread_state64* regs = &((ucontext_t*)ctx)->uc_mcontext->__ss;
    uint64_t pc = regs->__pc, lr = regs->__lr;
    PacResult r = pac_lr_step(&keys, *(const uint32_t*)pc, regs->__sp, &pc, &lr);
    if (r != PAC_HANDLED) _exit(r == PAC_INVALID ? 91 : 92);
    regs->__pc = pc;
    regs->__lr = lr;
    ++traps;
}
int main(void) {
    arc4random_buf(&keys, sizeof keys);
    struct sigaction action = {.sa_sigaction = fault, .sa_flags = SA_SIGINFO};
    sigemptyset(&action.sa_mask);
    assert(sigaction(SIGILL, &action, NULL) == 0);
    assert(hardware_fixture(0) == 37 && traps == 0);
    assert(pac_fixture(0) == 37 && traps == 2);
    pid_t child = fork();
    assert(child >= 0);
    if (!child) { pac_fixture(1); _exit(1); }
    int status;
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 91);
    child = fork();
    assert(child >= 0);
    if (!child) { mixed_fixture(); _exit(1); }
    assert(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 91);
    child = fork();
    assert(child >= 0);
    if (!child) { hardware_fixture(1); _exit(1); }
    assert(waitpid(child, &status, 0) == child && WIFSIGNALED(status));
    assert(WTERMSIG(status) == SIGSEGV || WTERMSIG(status) == SIGBUS);
}
