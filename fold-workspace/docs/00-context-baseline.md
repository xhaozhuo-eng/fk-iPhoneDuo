# iPhone 18 Fold 项目技术基线（2026-12-10 已核实）

> 本文档整理自项目启动前的深度源码与公开资料核查，供 `iPhone 18 Fold` 频道全体成员共享复用，避免重复踩坑。

## 1. 项目总目标
基于开源用户态 XNU 兼容层 [`tiann/iDroid`](https://github.com/tiann/iDroid)（当前 `v0.2`），深度二改适配 **小米 18 Fold**，核心探索与落地方向包括：
1. 将苹果折叠屏 **iPhone Duo（`iPhone19,4` / `V68AP`）** 的 iOS 27 固件移植进 `iDroid`（或评估「先 `iPhone14,7` 验证工具链与 Tweak 注入 + 并行推进 `iPhone19,4` 移植」双轨方案）；
2. 实现**灵动岛与系统 UI 挖孔避让**的精准定制（适配小米 18 Fold 外屏居中单孔 + 内屏右上角单孔）；
3. 实现**内外屏热切换**（结合 Android 折叠态监听、铰链事件模拟、双显示管线与 GPU 输出尺寸重建）；
4. 打通 **`DYLD_INSERT_LIBRARIES` / `SpringBoard` Tweak 注入链**（用于灵动岛位置改造与折叠屏 UI 辅助适配）。

> **当前阶段约束**：小米 18 Fold **暂不可连接真机测试**，现阶段优先推进所有**离线可闭环任务**（架构规划、情报调研、本地环境与源码拉取、IPSW 解包与 `isa_census` 分析、指令重写器/Tweak 脚手架/代码改造、真机探针脚本预备）。

---

## 2. 硬件与固件核查基线（2026-12-10）

| 维度 | Apple iPhone Duo（已核实） | 小米 18 Fold（已核实） | 关键差异与适配含义 |
|---|---|---|---|
| **标识 / 主板** | `iPhone19,4` / `V68AP`（A3447、A3719–A3721） | HyperOS 4（Android 17） | — |
| **可用 IPSW** | iOS 27.2.1 Build **`24B91034`**（`iPhone19,4_27.2.1_24B91034_Restore.ipsw`） | — | 注意 `iDroid` 当前跑的是 `iPhone14,7` 的 `24B156`，二者 Build 不同 |
| **外屏** | 5.4"（5.36" 矩形）/ **1398×2034**（460 ppi，**1.455:1**） | 5.38" / **1712×1168**（**1.466:1**） | 比例误差 < 1% |
| **内屏** | 7.6"（7.58" 矩形）/ **1878×2670**（430 ppi，**1.422:1**） | 7.58" / **2364×1672**（**1.414:1**） | 尺寸与比例几乎同模（√2:1） |
| **前摄与灵动岛** | 外屏**角落单孔** + 内屏**屏下摄像头（UDC）**；内外屏均支持灵动岛；侧边 Touch ID（无 Face ID） | 外屏**居中单孔** + 内屏**右上角单孔** | 挖孔位置不完全一致，需用 `SpringBoard` Tweak 或 `MobileGestalt` 调整灵动岛坐标/显隐 |
| **SoC / CPU** | **A20 Pro**（`t8160`，2nm N2，Armv9.4-A 对齐，SME/SME2）；系统切片 **`arm64e.x1`**（Mach-O subtype 12，含 **CPA2 `addpt`/`subpt`/`maddpt`/`msubpt`** 与 **`FEAT_PAuth_LR`**） | **玄戒 O3（XRING O3）**，10 核全大核（2×C1-Ultra + 4×C1-Premium + 4×C1-Pro，Arm Lumex **Armv9.3-A**，**支持 SME/SME2**） | **核心硬坎**：Armv9.3-A 基线不含 Armv9.5-A `FEAT_CPA`/`PAuth_LR`，需离线 1:1 指令重写（类似 `tpidrro_el0`）或软模拟兜底 |
| **GPU** | Apple A20 Pro 7-core GPU | 16 核 **Mali-G2-Ultra-NX** | 需关注 `metal2vulkan` / `reims-vgpu` 对 Mali 新架构支持（参考仓库 Issue #28 / PR #24） |

---

## 3. `tiann/iDroid` 源码实读基线

1. **固件硬编码点（换 `iPhone19,4` 必改）**：
   - `app/src/dev/idroid/panel/FirmwareDownload.java`（L38–47）：硬编码 `iPhone14,7` / `24B156` URL、文件大小与成员名。
   - `tools/fwprep/install.go`（L15–19）：硬编码 `systemImage`、`cryptexImage`、`DeviceTree.d27ap.im4p`。
   - `tools/fwprep/cache.go`（L50–59、L150、L256）与 `kernel/loader.cpp`（L68、L175、L186–203、L445）：硬编码 `dyld_shared_cache_arm64e*`、`QuartzCore` 24B156 补丁偏移（`0x184301BB4`、`0x1846BA540`）。
   - `tools/fwprep/registry.go`（L196–233、L440–457）：硬编码 `D27AP`/`iPhone14,7`/`chip-id 0x8110`/单 `disp0`。
   - `kernel/bsd_sysctl.cpp`（L54–161）：硬编码 `D27AP`、`iPhone14,7`、`T8110`、`24B156`、`FEAT_SME=0` 等。
   - `tools/fwprep/launchd.go`：LaunchDaemons 禁用/保留白名单（需按 `V68AP` 重新裁剪）。
   - 现成扫描工具：`fw/isa_census.py`（可直接扩展扫描 `arm64e.x1` 的 `addpt`/`subpt`/`PAuth_LR` 等指令频次）。

2. **显示、GPU 与折叠热切换断点**：
   - `app/AndroidManifest.xml`（L24）：`MainActivity` 锁定 `screenOrientation="portrait"`，`configChanges` 缺 `screenLayout|smallestScreenSize`。
   - `app/src/dev/idroid/panel/MainActivity.java` & `PanelView.java`：未接入折叠态/铰链监听；CPU 链路 `onFrame` 已按帧宽高重算 `screen`，但 GPU `DisplayLink` + `app/jni/display.c` 未联动重算。
   - `kernel/hostlink.cpp`：缺少宿主→客体折叠态/铰链角控制协议包。
   - `kernel/iokit.cpp`：硬编码 `kPanelWidth=1170, kPanelHeight=2532`（L64）、单 `FrontBuffer`、`IOHID` 仅支持 digitizer(0x0D)/consumer(0x0C)、`io_service_add_interest_notification` 返回空不触发（L1412）。
   - `gpu/host/gpu-host.cpp` & `gpu/host/display_out.hpp`：启动时固定单尺寸 `--mode 1170x2532` 创建 `AImageReader` 与 `RvgWindowConfig`，不支持运行中动态重建。

3. **签名、权限与 Tweak 注入（已具备关键基础设施）**：
   - `kernel/codesign.cpp`：不校验证书，读取 Mach-O 内嵌 XML/DER entitlements，无条件返回 `CS_VALID|...|PLATFORM_BINARY|ENTITLEMENTS_VALIDATED`（`guest/installer/entitlements.plist` 为官方示范，ad-hoc 签名即可拿 `platform-application` + `no-sandbox`，**因此无需 TrollStore**）。
   - `kernel/bsd.cpp`：
     - L1296–1303：`__mac_syscall("AMFI", 90)` 直接返回 **`0x3FF`**（全开 `DYLD_INSERT_LIBRARIES` / interposing）。
     - L284–295：`fcntl(F_ADDSIGS / F_CHECK_LV)` 全部放行。
     - L211–226：`do_mmap` 对任何 `PROT_EXEC` 映射的第三方 `.dylib` 自动执行 `loader::rewrite_tpidrro`。
     - L1339–1370：Sandbox 策略永不拒绝。
   - `kernel/main.cpp`（L82）+ `kernel/proc.cpp`（L128–134）+ `app/.../Kernel.java`（L49）：已原生支持 `files/ikernel.args` 传入 `--only <进程名> --guest-env DYLD_INSERT_LIBRARIES=...`；只需实测验证 `codesign.cpp` L169 的 `CS_RESTRICT (0x800) | CS_REQUIRE_LV (0x2000)` 是否会干扰 `dyld-1378`（必要时 1 行移除）。

4. **上游社区参考 PR / Issue（截至 2026-12-10）**：
   - [PR #58](https://github.com/tiann/iDroid/pull/58)：本地 IPSW 安装支持；
   - [PR #46](https://github.com/tiann/iDroid/pull/46)：Pixel 6 缺失 ARM64 指令软模拟实验；
   - [PR #24](https://github.com/tiann/iDroid/pull/24)：玄戒 O1 实验性 GPU 渲染支持；
   - [Issue #28](https://github.com/tiann/iDroid/issues/28)：Mali GPU 支持追踪。

## 4. 待核验关键缺口（适合纳入离线前置任务）
1. `iPhone19,4_27.2.1_24B91034_Restore.ipsw` 的实际下载链接、成员文件名、是否可直接下载解包并运行 `fw/isa_census.py` 扫描 `arm64e.x1` 指令分布；
2. `DeviceTree.v68ap.im4p` 中双屏节点（`disp0`/`disp1` 或单屏多 mode）、铰链传感器节点及 `QuartzCore` 补丁偏移；
3. `24B91034` / iOS 27 中 `SpringBoard` `SBSystemAperture*` 相关类与方法签名（供灵动岛 Tweak 使用）；
4. 本地 Windows（及 WSL/Mac 可用性）的构建工具链现状（Go / Android NDK / Xcode or Linux cross-clang for iOS dylib / `ipsw` CLI 等）；
5. 真机探针脚本（待手机可连后一键采集 `/proc/cpuinfo` `Features`、`vulkaninfo`/GPU 扩展、屏幕参数与折叠 `FoldingFeature` 信息）。
