# iPhone 18 Fold — Mac 交接手册（HANDOFF）

> 交接时间：2026-12-10 | 仓库：`https://github.com/xhaozhuo-eng/iPhon-18-Fold`  
> 分支约定：`main` = 上游 `tiann/iDroid` 锁定基线（`aae91ce`，**严禁直接改动**）；`fold/dev` = 项目唯一开发分支（已设为默认分支）。

## 1. 项目目标与已拍板架构
基于 `tiann/iDroid` 深度二改适配 **小米 18 Fold**（玄戒 O3 Armv9.3-A + Mali-G2-Ultra-NX）：
- **架构路线（已拍板）**：双轨并行 + 兜底轨 C（详见 `fold-workspace/docs/01-master-plan.md`）。
  - **轨 A（交付主线）**：在 `iPhone14,7 / D27AP / 24B156` 已有验证固件上打通 Android 折叠壳层、hostlink 折叠协议、gpu-host 动态重建与 SpringBoard 灵动岛避让 Tweak。
  - **轨 B（攻坚线）**：移植 `iPhone19,4 / V68AP / iOS 27.2.1 (24B91034)`（iPhone Duo），攻克 `arm64e_x1`（CPA2 `addpt` 等）离线指令普查与重写器、V68AP 双屏/铰链 IOKit 模拟。
  - **兜底轨 C**：若 G2/G3 不达标，退化为 SIGILL 软模拟冷路径（C1）或 14,7 伪双屏折叠壳层（C2）。
- **当前硬约束**：小米 18 Fold 手机暂未到位（真机联调暂缓）；本仓库为**公开仓库**，**严禁提交任何 Apple 受版权保护的固件/镜像/解码全量 DT/DSC 二进制**（`.gitignore` 已屏蔽 `*.ipsw`、`*.aea`、`*.dmg`、`*.im4p`、`kernelcache*`、`dyld_shared_cache*`、`fold-workspace/firmware/`、`fold-workspace/artifacts/build/`）。

## 2. 已完成进度（M0 + Wave 1 + Wave 2A 全部闭环）

| 阶段/任务 | 状态 | 关键结论与产出路径 |
|---|---|---|
| **G0 环境门 / G1 IPSW 门** | **PASS** | `24B91034` 全部 4 个 `.dmg.aea` 的公开 `fcs-key-url` 实测返回 HTTP 200 合法 PEM，与 `tools/fwprep/aea` 机制完全一致，零密钥阻塞 |
| **G3 V68AP 硬件依赖门** | **有条件 PASS** | 已实证解构 `DeviceTree.v68ap.im4p` 与 `kernelcache.release.v6x-pandia`，无不可绕过硬件硬死锁；待 W2-2 补齐 QuartzCore 偏移与 Slide Info 版本后正式签发 |
| **W1-1～W1-7** | **已完成** | `fold-workspace/docs/00`～`09`、`fold-workspace/artifacts/probe/`（含 Mock 自测） |
| **W2-1 设备画像与零回归** | **已完成**（`7cb0729`） | Go/C++/Java/gpu-host 全部接入 `profiles/d27ap-14,7.json` 与 `profiles/v68ap-19,4.json`；`d27ap` 67/67 回归全绿；已实测打出签名对齐 `idroid.apk`（`docs/10-profile-regression.md`） |
| **W2-4 V68AP 实证解构** | **已完成** | `docs/13-v68ap-devicetree-iokit.md`：实证 `RELEASE_ARM64_T8160`、`chip-id=0x8160`、`board-id=0x0E`、外屏 `disp0` `1398×2034@460ppi`（右上孔 `Jindo`）+ 内屏 `dispsec` `1878×2670@430ppi`（屏下 `BlankableRR` + 中轴 `Fold`）+ 铰链 + 侧键 Touch ID；列出 3 处必改项（Exclave 清零、4 个无线/基带节点、`bsd_sysctl.cpp` 残留硬编码） |
| **W2-8 Mali GPU 兼容方案** | **已完成** | `docs/17-gpu-compat-plan.md`：PR #24/#12/#60 精确冲突裁决（`lower/fragment/color.rs` 全采用 PR #12）、四层降级开关矩阵、`gpu-compat.env` 与两级递进 `GpuWatch` |

## 3. Mac 接手后立即推进清单（Wave 2B → Wave 2C → M1 闭环）

按以下顺序/并行度推进（全部可在无小米 18 Fold 真机下离线闭环，且在 Mac 上可用 Xcode 原生编译 `aperture.dylib`）：

1. **检查并准备 Mac 本地工具链**（产物与固件均放被 gitignore 的本地目录，严禁入库）：
   - 核查：`go`（1.26+）、`ipsw`（`blacktop/tap/ipsw` v3.1.761+）、`cmake`、`ninja`、Xcode（含 iPhoneOS SDK / `xcrun` / `codesign`）、Android SDK & NDK（API 33–36 / NDK 28）、JDK 17、Python 3.12、Rust + `aarch64-linux-android`（用于可选重编 `libreims_vgpu.so`）。
2. **W2-2：`iPhone19,4` OS Cryptex 离线解包 + `arm64e_x1` 指令普查（裁定 G2 + 闭环 G3）**
   - 仅用 HTTP Range 提取 `141-28400-104.dmg.aea`（2.25 GiB，官方 CDN 见 `fold-workspace/docs/06-ipsw-intel.md`，**无需下载 13 GB 全量 IPSW**），用 `ipsw fw aea` 解密并提取 `dyld_shared_cache_arm64e_x1*`（存至 `fold-workspace/firmware/24B91034/`，已被 gitignore）。
   - 核实 Slide Info 版本（v5 vs v6）、定位 `QuartzCore` `AccelServer::renderer()` / `CAMetalContextCreate()` 候选偏移、核实 `SpringBoard` 符号（`SBSuppressDynamicIslandCompletely` / `SBSystemApertureViewController`）。
   - 扩展 `fw/isa_census.py` 扫描 `dyld_shared_cache_arm64e_x1` 与 `kernelcache`，统计玄戒 O3（Armv9.3-A）不支持的 CPA2（`ADDPT`/`SUBPT`/`MADDPT`/`MSUBPT`）、`FEAT_PAuth_LR`、`SME`/`SME2` 等指令频次，产出 `fold-workspace/docs/11-isa-census-report.md` 与 `fold-workspace/artifacts/isa-census/report-19,4.json` 并裁定 **G2**。
3. **W2-6 + W2-4 实证修正：轨 A 折叠壳层 + hostlink 折叠协议 + iokit/gpu-host 动态切屏**
   - 将 `docs/13-v68ap-devicetree-iokit.md` 的实证字段回填 `profiles/v68ap-19,4.json`，并在 `tools/fwprep/registry.go` 落地 Exclave 清零与 4 节点剔除、补齐 `kernel/bsd_sysctl.cpp` 残留硬编码。
   - 实现 `AndroidManifest.xml` 解锁竖屏 + 折叠态监听 + 手动切屏兜底 + 升级版两级 `GpuWatch`（`docs/17`）+ hostlink 折叠协议（`docs/15-fold-protocol.md`）+ `kernel/iokit.cpp` 动态面板/IOHID 铰链事件 + `app/jni/display.c` & `gpu/host/gpu-host.cpp` 动态重建 + 协议模拟器单测 + 原生 `scripts/build-apk.sh` 编译出最新 APK。
4. **W2-5：SpringBoard 灵动岛避让 Tweak（Mac 原生 Xcode 编译与 ad-hoc 签名）**
   - 按 `docs/07-springboard-and-toolchain-intel.md` 纠偏后的真实类名（`SBSystemApertureController` / `SBSystemApertureViewController` / `SBSystemApertureContainerView` / `SBSystemApertureDefaults`，注意无 `SBSAContainerViewController`）编写 `tweaks/aperture/` 纯 C + ObjC Runtime 源码，在 Mac 上用 `xcrun -sdk iphoneos clang -arch arm64e` + `codesign -f -s -` 直接编出 `aperture.dylib`（用 `file` / `otool -L` / `codesign -dv` 验明 `arm64e` 切片与签名），静态审计 `kernel/codesign.cpp:L169` 的 `CS_RESTRICT`，产出 `docs/14-tweak-usage.md`。
5. **W2-3：CPA2 离线指令重写器 + 编码级单元测试**（紧接 W2-2 G2 结论，交付 `docs/12-rewriter-design.md` 与离线单测）。
6. **W2-7：探针脚本 v2 + 验收清单 v2 + M2/M3 上机剧本**（将 `docs/08` Tier 0/1 Vulkan Checklist 与 `docs/17` `gpu-compat.env` 自动生成合入 `fold-workspace/artifacts/probe/`，理想 + Mali 降级双 Mock 自测通过，交付 `docs/09` v2 与 `docs/16-m2-m3-bringup-playbook.md`）。
7. **可选 W2-8 实施**：在 Mac 上配置 Rust `aarch64-linux-android` target，按 `docs/17-gpu-compat-plan.md` 拆迁 PR #24/#12 Mali 降级补丁并编译 `libreims_vgpu.so`。

## 4. 关键文档索引（`fold-workspace/docs/`）
- `00-context-baseline.md` — 已核实硬件/固件/源码基线
- `01-master-plan.md` — 双轨主规划、决策门 G0–G4、M0–M3 与 Wave 1/2 任务卡
- `04-hardcode-inventory.md` / `05-device-profile-design.md` / `10-profile-regression.md` — 设备画像设计与 67/67 零回归验证
- `06-ipsw-intel.md` — `iPhone19,4` 24B91034 官方 CDN、成员偏移与 AEA 公钥实证
- `07-springboard-and-toolchain-intel.md` — iOS 27 SpringBoard 灵动岛真实类链路
- `08-gpu-vulkan-intel.md` / `17-gpu-compat-plan.md` — PR #24/#12/#46/#58/#60 精读、Vulkan Checklist 与 Mali 降级方案
- `13-v68ap-devicetree-iokit.md` — V68AP 设备树实证解析与 G3 结论