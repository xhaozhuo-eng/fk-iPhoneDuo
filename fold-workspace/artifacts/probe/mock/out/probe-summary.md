# Xiaomi 18 Fold Device Probe Summary (mock)

- Timestamp: 2026-12-10 11:42:50 +08:00
- Kernel: `Linux 6.12.23` | Cores: `10` | RAM: `15.62 GB` | `/data` Free: `286.1 GB` | SELinux: `Enforcing`
- Detected Resolutions: `1168x1712, 1672x2364` | FoldState: `DeviceState=OPENED`

## Gate Checks

| Check | Status | Detail | Strategy Impact |
|---|---|---|---|
| `CPU_BASE_V83` | **PASS** | atomics/lrcpc/jscvt/paca/pacg -> True | Track A & B baseline (iDroid requires Armv8.3) |
| `CPU_SME2` | **PASS** | sme=True, sme2=True | Track B sysctl FEAT_SME/SME2 advertisement |
| `CPU_ARM64EX1` | **WARN** | cpa/cpa2=False, pauth_lr=False | WARN means W2-3 CPA2/PAuth_LR offline rewriter is MANDATORY for Track B |
| `KERNEL_VER` | **PASS** | Linux 6.12.23 (need >= 5.13) | PR_PAC_SET_ENABLED_KEYS & seccomp |
| `RAM_GE_8GB` | **PASS** | 15.62 GB | iOS 27 boot requires >= 8 GB RAM |
| `DISK_GE_50GB` | **PASS** | /data free 286.1 GB (need >= 50 GB) | IPSW + unpacked rootfs (~28-40 GB) |
| `VULKAN_EXTS` | **PASS** | Required exts present=True | WARN falls back to CPU renderer or needs metal2vulkan patch |
| `PHANTOM_PROC` | **PASS** | max_phantom_processes='2147483647' | Must lift limit (>256 or disable in Developer Options) before boot |
| `FOLD_DISPLAY` | **PASS** | Resolutions=1168x1712, 1672x2364; FoldState=DeviceState=OPENED | Feeds W2-6 fold shell & cutout alignment |

## Vulkan Checklist

- `VK_KHR_swapchain`: True
- `VK_EXT_attachment_feedback_loop_layout`: True
- `VK_ANDROID_external_memory_android_hardware_buffer`: True
- `VK_KHR_external_semaphore_fd`: True
- feature `shaderOutputViewportIndex`: True