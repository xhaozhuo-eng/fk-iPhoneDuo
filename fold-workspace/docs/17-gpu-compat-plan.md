# W2-8：Mali-G2-Ultra-NX（玄戒 O3）GPU 兼容适配方案与 PR 补丁冲突评估

> 撰写人：网络搜索 | 查证日期：2026-12-10 | 对应任务：W2-8  
> 源码只读基线：`D:\iPhone-18-Fold\iDroid\`（`fold/dev` 分支，锁定 `reims-vgpu@abc5591` + `metal2vulkan@ea3ae5c`），结合 `gpu/patches/metal2vulkan.patch`（22.6 KB）、`gpu/patches/reims-vgpu.patch`（216.9 KB）、`gpu/host/gpu-host.cpp`、`app/src/dev/idroid/panel/{Gpu,Kernel,MainActivity}.java`、`scripts/boot-gpu.sh`、`08-gpu-vulkan-intel.md`，以及 `tiann/iDroid` GitHub **PR #24**、**PR #12**、**PR #60** 的逐行真实 diff。

---

## 1. 一句话结论

**在 `fold/dev` 上拆迁 3 项 Mali 降级补丁 + 升级版 `no-gpu` 自动回退机制完全可行（总工作量约 2.5–3.5 人天，需在装有 Rust/Cargo 的环境重建 `libreims_vgpu.so`），核心风险点仅集中在 `metal2vulkan` 内 PR #24 与 PR #12 对 4 个 Rust 文件的叠加冲突（必须语义合入并舍弃 PR #24 的 `color.rs` 近似补丁）；配合分层运行时降级矩阵与 W2-7 探针联动，可保证小米 18 Fold 到手后 5 分钟内必定进入可出画面状态。**

---

## 2. 四项拆迁补丁的精确改动文件与冲突评估

### 2.1 当前 `fold/dev` GPU 补丁基线速览

- `gpu/patches/metal2vulkan.patch`（9 个内部文件）：`blit.rs`、`device.rs`、`driver_guard.rs`、`fill.rs`、`lib.rs`、`pipeline.rs`、`render.rs`、`submit.rs`、`tests/memory.rs`（主要是 Qualcomm `vkCmdFillBuffer` 跳过修复、Android 着色器编译器 `SIGSEGV` 隔离 `driver_guard.rs`、`M2V_DUMP_SPIRV` 日志）。
- `gpu/patches/reims-vgpu.patch`（95 个内部文件）：未触碰 `crates/reims-vgpu-vulkan/src/rt_platform/render_pipeline.rs` 与 `build.rs`。
- `gpu/host/gpu-host.cpp`：W2-1 已参数化默认 `mode_width`/`mode_height` 为 `profile::kPanelWidth/kPanelHeight`，且支持 `--env KEY=VAL` 透传给 `libreims_vgpu.so`；PR #24 / #12 / #60 **均未修改 `gpu-host.cpp`**。
- `app/src/dev/idroid/panel/{Gpu,Kernel,MainActivity}.java`：`Gpu.java` 已原生支持读取 `files/no-gpu` 与 `files/gpu-host.args`，但尚未集成 PR #60 的 `GpuWatch.java` 日志监控自动降级。

### 2.2 四项补丁逐项拆迁与冲突矩阵

| 补丁项 | 源 PR | 精确改动文件清单 | 与 `fold/dev` 冲突等级 | 与其他待拆迁 PR 的交叉冲突 | 改造要点（去硬编码 / 适配玄戒 O3） | 预估工作量 |
|---|---|---|---|---|---|---|
| **① `nullDescriptor` 绕过补丁**（缺失 `VK_EXT_robustness2` 时用 `PARTIALLY_BOUND` 跳过空描述符写入） | **PR #24** | `metal2vulkan` 内 4 文件：<br>• `crates/metal2vulkan-runtime/src/floor.rs`<br>• `crates/metal2vulkan-runtime/src/arrays.rs`<br>• `crates/metal2vulkan-runtime/src/device.rs`<br>• `crates/metal2vulkan-runtime/src/tests/arrays.rs` | **低**（PR #24 基于同一 `ea3ae5c` 基线，仅 `device.rs` 邻近 `fill_skips` 上下文） | **高（与 ③ PR #12 交叉冲突于 `arrays.rs`、`device.rs`、`tests/arrays.rs`）** | 1) 去除 PR #24 在 `Gpu.java` 写死的 `"dijun" && "O1"` 判断；<br>2) `floor.rs` 改为支持 **`IDROID_MALI_NULL_DESC_FALLBACK=auto\|1\|0`**（默认 `auto`：若驱动缺少 `VK_EXT_robustness2` 但支持 `descriptorBindingPartiallyBound`，自动启用降级并打清晰日志；也兼容旧环境变量 `IDROID_MALI_PARTIAL=1`）。 | **0.5–1.0 人天**（含与 PR #12 合并联调） |
| **② `R32Float` 矢量路径混合关闭**（Mali 缺失 `VK_FORMAT_R32_SFLOAT` `COLOR_ATTACHMENT_BLEND_BIT` 时关闭 QuartzCore `path_*_lph` attachment 2 blending） | **PR #24** | `reims-vgpu` 内 2 文件：<br>• `crates/reims-vgpu-vulkan/src/rt_platform/render_pipeline.rs`（+12 行）<br>• *(可选顺带吸收)* `crates/reims-vgpu-vulkan/build.rs`（+2 行，允许 macOS 交叉编译 Android 时复用 `RVG_METALLIB_DIR`） | **无（0 冲突）**（现行 `reims-vgpu.patch` 未改这 2 个文件） | **无**（PR #12 / #60 不碰 `reims-vgpu`） | 1) 将 PR #24 的 `IDROID_MALI_PARTIAL=1` 静态开关升级为启动时查 **`vkGetPhysicalDeviceFormatProperties(VK_FORMAT_R32_SFLOAT)`**：无 `COLOR_ATTACHMENT_BLEND_BIT` 自动触发，并允许 **`IDROID_MALI_NO_R32F_BLEND=auto\|1\|0`** 强制覆盖；<br>2) 记录一次 `warn` 日志方便真机验收核对。 | **0.25 人天** |
| **③ Shadow-Image 拷贝回退 + Core Animation 降级开关**（缺失 `VK_EXT_attachment_feedback_loop_layout` 时改用 Set 2 Alpha Shadow 拷贝，解决 `luma_boost_lph`/`fixed_frag_lph` 崩溃） | **PR #12**（主方案）+ **PR #24**（Guest env 兜底） | `metal2vulkan` 内 18 文件（+1,339/-8）：核心为 `arrays.rs`、`device.rs`、`pass.rs`、`pipeline.rs`、`render.rs`、`render_encoder.rs`、`texture.rs`、`device/profile.rs`、`lower/fragment/color.rs`、`pipeline/link.rs` 及单测；<br>Java/脚本侧：`Gpu.java`、`scripts/boot-gpu.sh` | **中**（`metal2vulkan.patch` 为“补丁套补丁”，`device.rs`、`pipeline.rs`、`render.rs`、`submit.rs` 需在真实 `work/src/metal2vulkan` 树上合并后重跑 `scripts/gpu-sources.sh save`） | **高（与 ① PR #24 冲突于 4 文件，见第 2.3 节精确裁决）** | **关键极限陷阱（实读 PR #12 `profile.rs` 发现）**：PR #12 的 `alpha_plane_shadows()` 要求 `maxPerStageDescriptorUpdateAfterBindSampledImages >= 327,680`（原 262,144 + 额外 65,536 shadow 槽位）！若 Mali-G2-Ultra-NX 的 sampled image 上限 `< 327,680`，Shadow-Image 回退会静默关闭——因此必须保留 `--guest-env CA_DISABLE_LUMA_BOOST=1` 与 `CA_DISABLE_BACKDROP_COMPUTE=1` 作为二级保险。 | **1.0–1.5 人天**（含 `cargo test` 跑通） |
| **④ `no-gpu` 自动回退机制**（监控管线编译拒绝 / GPU Host 异常崩溃，自动降级重启出画面） | **PR #60**（升级改造） | Android App 层 5 文件：<br>• 新增 `app/src/dev/idroid/panel/GpuWatch.java`<br>• `app/src/dev/idroid/panel/Kernel.java`（+19/-1）<br>• `app/src/dev/idroid/panel/MainActivity.java`（+1）<br>• `app/res/values{,-zh}/strings.xml`（+3）<br>• *(增强)* `SettingsActivity.java`（增加清除/切换 GPU 模式入口） | **极低（近乎 0 冲突）**（`Kernel.java`/`MainActivity.java` 与 W2-1 改动无重叠行） | **无** | **修复 PR #60 原版 3 个工程缺陷**：<br>1) 原版只读 `ikernel.log` **前 64 KiB**（完整启动日志常超 64 KiB），改为增量追踪文件尾部（tail）；<br>2) 原版一遇报错即永久写死 `no-gpu` 退回 CPU，升级为 **L0 全特性 → L1 Mali 安全模式（注入 `IDROID_MALI_*` + `CA_DISABLE_*`）→ L2 纯 CPU（进程内状态）** 两级递进回退；<br>3) 同步监控 `gpu-host.log` 中的 `below floor` / `rt-refused` / 进程异常退出（含 `SIGSEGV`），并在设置页提供一键重置 `gpu-mode` 按钮。 | **0.5 人天**（纯 Java，Windows 本机 `build-apk.sh` 直接可编） |

### 2.3 PR #24 与 PR #12 在 `metal2vulkan` 内的 4 处精确冲突裁决

严禁直接手改 `gpu/patches/metal2vulkan.patch`（“补丁套补丁”极易偏移错行）；必须遵循 `scripts/gpu-sources.sh` 规范，在 `work/src/metal2vulkan` 真实 Git 树上依次合入后执行 `scripts/gpu-sources.sh save` 重生干净补丁：

1. **`crates/metal2vulkan-runtime/src/arrays.rs`（高冲突）**：
   - *冲突原因*：PR #12 扩展了 Set 2 描述符容量并新增 `place_plane_shadow(...)`；PR #24 给 `Arrays`、`Made`、`make_plane_set`、`fill` 传入 `nulls: bool` 参数，在 `!nullDescriptor` 时跳过 `vkUpdateDescriptorSets` 的空占位写入。
   - *合入策略*：**先打 PR #12，再把 PR #24 的 `nulls: bool` 门控叠加到 `Made` 与 `make_plane_set` / `fill` 中**；特别注意新增的 `place_plane_shadow` 槽位在 `nulls == false` 时仅靠 `PARTIALLY_BOUND` 跳过空槽初始化，写实视图时行为完全一致。
2. **`crates/metal2vulkan-runtime/src/device.rs`（中冲突）**：
   - *冲突原因*：PR #24 改为仅在启用 `VK_EXT_robustness2` 时向 `vkCreateDevice` 链入 `robustness2` feature 结构体，并把 `null_descriptor: bool` 传入 `objects(...)`；PR #12 则在 `Device::new` 和 `objects(...)` 中传入 `capabilities.feedback_loop` 与 `translator.profile().alpha_plane_shadows()`。
   - *合入策略*：将 `objects(...)` 的布尔散参收敛为一个小结构体 `ArrayPolicy { nulls: bool, feedback_loop: bool, alpha_plane_shadows: bool }`，消除参数顺序错位风险，同时保留 `fold/dev` 现有的 `fill_skips`（Qualcomm 专有修复，对 Mali 恒为 `false`）。
3. **`crates/metal2vulkan/src/lower/fragment/color.rs`（语义冲突——直接舍弃 PR #24 片段）**：
   - *冲突原因*：PR #24 在无 feedback loop 时对 `fixed_frag_lph` 做了“近似不透明 alpha”的 hack；而 PR #12 在同一函数 `extended_unorm_read` 实现了标准的双平面 alpha shadow-image 真实采样。
   - *合入策略*：**全量采用 PR #12，舍弃 PR #24 的 `color.rs` hunk**。若目标机因 sampled image `< 327,680` 导致 `alpha_plane_shadows()` 返回 `false`，直接走运行时 `--guest-env CA_DISABLE_LUMA_BOOST=1` 兜底，视觉与稳定性均优于硬编码近似。
4. **`crates/metal2vulkan-runtime/src/tests/arrays.rs`（低冲突）**：
   - *合入策略*：按合并后的 `ArrayPolicy` 签名同步更新测试调用，并新增 1 条单元测试覆盖 `nulls=false && alpha_plane_shadows=true` 组合。

### 2.4 构建依赖与执行时机说明

- **前置依赖**：重编 `libreims_vgpu.so` / `libreims_vgpu_compile.so` 需要 **Rust/Cargo + `aarch64-linux-android` target + Android NDK 28.2**（W1-1 确认本机 Windows 暂未装 Rust，而 D 盘空间充裕，可在需要执行 W2-8 代码落地前将便携版 `rustup/cargo` 安装到 `D:\iPhone-18-Fold\tools\rust\`，全缓存指向 D 盘，或在团队 Mac 上统一交叉编译）。
- **零等待项**：**补丁 ④（`GpuWatch` 两级自动回退 + `gpu-profile.env` 读取框架）纯属 Android Java 层改动**，不依赖 Rust，现在即可在 Windows 本机用 `scripts/build-apk.sh` 直接编入 APK 并与 W2-7 探针完成协议对接！

---

## 3. 运行时降级开关矩阵（环境变量 + CLI + 探针联动）

### 3.1 完整控制面矩阵（按生效层级分层）

为了避免任何机型硬编码（如 PR #24 的 `dijun/O1`），`fold/dev` 统一通过 **“探针结论文件 → App 启动器自动拼装 → `gpu-host` / `ikernel` CLI 与环境变量”** 三层解耦控制：

| 开关名 | 作用进程 | 注入方式（App / ADB 手动调试） | 触发条件（对应 W2-7 探针字段） | 作用与副作用 |
|---|---|---|---|---|
| **`IDROID_MALI_NULL_DESC_FALLBACK`**<br>(`auto` / `1` / `0`，兼容 `IDROID_MALI_PARTIAL=1`) | `gpu-host` → `libreims_vgpu.so` (`metal2vulkan`) | App：`Gpu.configureHost()` 写入 env，或 `files/gpu-host.args` 传 `--env IDROID_MALI_NULL_DESC_FALLBACK=1`<br>ADB：`HOST_ENV="IDROID_MALI_NULL_DESC_FALLBACK=1"` | `VK_EXT_robustness2` 缺失 **或** `nullDescriptor == false`（前提：`descriptorBindingPartiallyBound == true`） | 放宽 `floor.rs` 硬门槛，跳过 null 描述符写入；极少数越界采样 shader 可能出现未定义像素，但桌面与常规 App 正常。 |
| **`IDROID_MALI_NO_R32F_BLEND`**<br>(`auto` / `1` / `0`) | `gpu-host` → `libreims_vgpu.so` (`reims-vgpu`) | App：`files/gpu-host.args` 传 `--env IDROID_MALI_NO_R32F_BLEND=1`<br>ADB：`HOST_ENV="IDROID_MALI_NO_R32F_BLEND=1"` | `VK_FORMAT_R32_SFLOAT` 缺少 `COLOR_ATTACHMENT_BLEND_BIT` | 对 QuartzCore `path_*_lph` 关闭 attachment 2 混合，防止矢量路径管线被拒崩溃；重叠边缘抗锯齿略降。 |
| **`IDROID_ALPHA_SHADOW`**<br>(`auto` / `1` / `0`) | `gpu-host` → `libreims_vgpu.so` (`metal2vulkan`) | App：`--env IDROID_ALPHA_SHADOW=1`<br>ADB：`HOST_ENV="IDROID_ALPHA_SHADOW=1"` | 缺失 `VK_EXT_attachment_feedback_loop_layout` **且** `maxPerStageDescriptorUpdateAfterBindSampledImages >= 327680` | 启用 PR #12 shadow-image 拷贝回退，保留完整双平面 alpha 混合画质；显存带宽开销轻微增加。 |
| **`CA_DISABLE_LUMA_BOOST=1`** | Guest iOS (`backboardd` / QuartzCore) | App：`Gpu.options()` 或 `files/ikernel.args` 追加 `--guest-env CA_DISABLE_LUMA_BOOST=1`<br>ADB：`boot-gpu.sh --guest-env CA_DISABLE_LUMA_BOOST=1` | 缺失 `VK_EXT_attachment_feedback_loop_layout` **且**（未编入 PR #12 **或** sampled images `< 327,680` **或** `luma_boost_lph` 仍报错） | 关闭 Core Animation 亮度增益管线，彻底规避两平面反馈环崩溃；HDR/高亮动画细节略降。 |
| **`CA_DISABLE_BACKDROP_COMPUTE=1`** | Guest iOS (`backboardd` / QuartzCore) | App / ADB：`--guest-env CA_DISABLE_BACKDROP_COMPUTE=1` | 双平面 `RGB10A8_2P_XR10` 缺少 Storage Image 视图能力，或 App Library 毛玻璃崩溃/出现竖直割裂缝 | 关闭计算着色器版背景采集（`backdrop_capture_compute_tile_lph`），退回常规渲染路径；略增毛玻璃耗时。 |
| **既有默认安全开关（始终保持开启）** | Guest iOS | `Gpu.options()` / `boot-gpu.sh` 默认自带 | 所有 Android Vulkan 驱动默认开启 | `--gpu-not cameracaptured`、`CA_DISABLE_PRECOMPILED_PIPELINES=1`、`CA_DISABLE_COMPRESSED_CG_IMAGES=1`、`RB_DISABLE_GPU=1`、`CA_DISABLE_COMPUTE_BLUR=1`。 |
| **`DISPLAY_LINK=0`** / 移除 `--display` | `gpu-host` + `ikernel` | App：去掉 `Gpu.start()` 中 `--display libidroidrelay.so`<br>ADB：`DISPLAY_LINK=0 scripts/boot-gpu.sh` | `VK_KHR_external_memory_fd` / `dma_buf` 导入异常或屏幕黑屏但日志显示有帧交换 | 绕过零拷贝外部内存直显，退回 `hostlink` 像素回读送显；帧率略降但可迅速隔离 WSI/dma-buf 问题。 |
| **`--mode WxH`** / `--refresh N` | `gpu-host` / `ikernel` | `files/gpu-host.args` 写入 `--mode 1398x2034`（或折叠/展开尺寸）；`ikernel.args` 传 `--refresh 60` | 折叠屏分辨率切换或高刷帧同步抖动时锁定 `60 Hz` | 最高优先级覆盖 `profile` 默认显示尺寸与刷新率。 |
| **进程内 L2** | App (`Gpu.start`) / `ikernel` | 应用内选择 CPU，省略 GPU 启动参数 | Tier 0 硬门槛缺失（非 `nullDescriptor` 项，如缺 `dualSrcBlend`、`maxSamplerAllocationCount < 4000`）或 L1 降级后仍建管线失败 | 完全关闭 `gpu-host`，100% 走 iOS CPU 软件合成出画面，作为最终保底。 |
| **`M2V_DUMP_SPIRV=<dir>`** + `REIMS_VGPU_LOG=debug` | `gpu-host` | 仅排障时 via `--env` 注入 | 真机遇到未知着色器编译崩溃（`driver_guard` 捕获 `SIGSEGV`） | 落盘失败管线的精确 SPIR-V 模块与颜色格式，供离线复现修复。 |

> **给 `gpu/host/gpu-host.cpp` 的轻量增强建议（约 30 行，零冲突）**：新增 `--probe-caps` 单次自检参数，启动后调用 `libreims_vgpu` 打印一行结构化 JSON（包含 `driverId`、`apiVersion`、`nullDescriptor`、`feedbackLoop`、`alphaPlaneShadows`、`r32fBlend`、`maxSamplerAllocationCount`、`recommendedProfile`: `L0|L1|L2`）即退出，让 `Gpu.probe()` 和 W2-7 探针能直接读取运行时真实决策结果，而不仅靠解析 `vulkaninfo` 文本！

### 3.2 与 W2-7 真机探针（`probe.ps1` / `probe.sh`）的自动联动约定

W2-7 探针已固化 `vulkan-checklist.json`。当探针在小米 18 Fold 跑完后，建议直接自动生成一个极简的 **`gpu-compat.env`**（同时支持一键 `adb push` 到 `/data/local/tmp/idroid-gpu/gpu-compat.env` 或 App `files/` 目录）：

```ini
# 由 W2-7 探针按 vulkan-checklist.json 自动生成（示例：假设 Mali-G2-Ultra-NX 缺 robustness2 与 feedback_loop）
GPU_TIER=L1_MALI_SAFE
HOST_ENV_IDROID_MALI_NULL_DESC_FALLBACK=1
HOST_ENV_IDROID_MALI_NO_R32F_BLEND=1
GUEST_ENV_CA_DISABLE_LUMA_BOOST=1
GUEST_ENV_CA_DISABLE_BACKDROP_COMPUTE=1
REFRESH_OVERRIDE=60
```

联动映射规则（一一对应，零手工猜参）：
1. **Tier 0 除 `VK_EXT_robustness2` 外任一硬门槛 FAIL**（如 Vulkan < 1.3、缺 `VK_EXT_calibrated_timestamps` / `bresenhamLines` / `dualSrcBlend` / `maxSamplerAllocationCount < 4000`）→ 输出 `GPU_TIER=L2_CPU_FALLBACK`（在内存中选择 CPU）。
2. **仅缺 `VK_EXT_robustness2`（且有 `descriptorBindingPartiallyBound`）** → 输出 `GPU_TIER=L1_MALI_SAFE` + `IDROID_MALI_NULL_DESC_FALLBACK=1`。
3. **缺 `VK_FORMAT_R32_SFLOAT:COLOR_ATTACHMENT_BLEND_BIT`** → 追加 `IDROID_MALI_NO_R32F_BLEND=1`。
4. **缺 `VK_EXT_attachment_feedback_loop_layout`**：
   - 若 `maxPerStageDescriptorUpdateAfterBindSampledImages >= 327680` 且已编入 PR #12 → 先试 `IDROID_ALPHA_SHADOW=1`（L0.5 完整画质），失败则由 `GpuWatch` 自动追加 `CA_DISABLE_LUMA_BOOST=1`；
   - 否则直接追加 `CA_DISABLE_LUMA_BOOST=1`。
5. **缺双平面 Storage View 能力（或默认保守首次点亮）** → 追加 `CA_DISABLE_BACKDROP_COMPUTE=1`。

---

## 4. 小米 18 Fold 到手 5 分钟保底出画面决策流（Day-1 Runbook）

```mermaid
flowchart TD
    T0["T+0 min：连上小米 18 Fold<br/>运行 W2-7 probe.ps1（耗时 ~20s）"] --> C0{"Tier 0 除 robustness2 外<br/>是否全部通过？"}
    C0 -- "否（硬门槛缺失）" --> L2["L2 保底路径（T+1 min）<br/>进程内选择 CPU<br/>→ CPU 软件合成进桌面"]
    C0 -- "是" --> C1{"是否暴露 robustness2 +<br/>feedback_loop + R32F blend？"}
    C1 -- "全通过" --> L0["L0 原生全特性启动（T+1 min）<br/>标准 gpu-host + GpuWatch 守护"]
    C1 -- "缺失任一项（Mali 常见）" --> L1["L1 Mali-Safe 模式启动（T+1.5 min）<br/>载入探针生成的 gpu-compat.env<br/>(NULL_DESC + NO_R32F_BLEND +<br/>CA_DISABLE_LUMA_BOOST/BACKDROP)"]
    L0 --> W0{"90s 内是否出现 HomeReady？"}
    W0 -- "是" --> OK["达成：硬件加速出画面！"]
    W0 -- "否（GpuWatch 捕获 pipeline 拒绝/崩溃）" --> L1
    L1 --> W1{"90s 内是否出画面？<br/>（若黑屏但有 swap 日志先试 DISPLAY_LINK=0）"}
    W1 -- "是" --> OK
    W1 -- "否（超过 120s 或持续 abort）" --> L2
    L2 --> OK_CPU["达成：T+4 min 内 CPU 保底出画面！<br/>同时保留 host.log / ikernel.log / M2V_DUMP_SPIRV 离线修补"]
```

### 5 分钟实操分档速查（手动 ADB 应急命令）

| 档位 | 目标耗时 | 一键触发命令（ADB 开发模式 / App 模式） | 预期验证日志 |
|---|---|---|---|
| **档位 L0（原生 GPU）** | T+1 min | `scripts/boot-gpu.sh` | `gpu-host.log` 含 `listening on`；`boot.log` 无 `Metal failed to build render pipeline` |
| **档位 L1（Mali 安全档）** | T+2 min | `HOST_ENV="IDROID_MALI_NULL_DESC_FALLBACK=1 IDROID_MALI_NO_R32F_BLEND=1" scripts/boot-gpu.sh --guest-env CA_DISABLE_LUMA_BOOST=1 --guest-env CA_DISABLE_BACKDROP_COMPUTE=1` | 绕过 `rt-refused-no-device`、`luma_boost_lph`、`path_*_lph`、`backdrop_capture_compute_tile_lph` 四大 Mali 崩溃点 |
| **档位 L1b（Mali + 禁零拷贝）** | T+3 min | 在 L1 前加 `DISPLAY_LINK=0 REFRESH=60` | 排除 `dma_buf` / WSI 呈现黑屏，强制走 `hostlink` 像素送显 |
| **档位 L2（CPU 绝对保底）** | T+4 min | App 从进程内 L2 选择 CPU | `ikernel` 不带 `--gpu` 启动，100% 摆脱 Mali 驱动差异，稳定点亮 iOS 桌面 |

---

## 5. 实施排期与对其他任务的接口依赖

1. **可立即实施（不依赖 Rust、不依赖真机）**：
   - 将 **补丁 ④（升级版 `GpuWatch.java` + `Kernel.java` + `MainActivity.java` + `gpu-compat.env` 加载器）** 合入 `fold/dev` Java 层（0.5 人天），并随 W2-6 折叠壳层一起用 Windows `build-apk.sh` 编入 APK。
2. **依赖 Rust 工具链（可在 D 盘安装便携 `rustup` 或在团队 Mac 编译，不依赖真机）**：
   - 在 `work/src/metal2vulkan` 上按第 2.3 节顺序合入 **PR #12 + PR #24（去 `color.rs` hack，升级自动门控）**，跑通 `cargo test` 后执行 `scripts/gpu-sources.sh save` 更新 `gpu/patches/metal2vulkan.patch`；
   - 在 `work/src/reims-vgpu` 上合入 **PR #24 `render_pipeline.rs` + `build.rs`**（升级动态 `R32_SFLOAT` 格式检测），执行 `scripts/gpu-sources.sh save` 更新 `gpu/patches/reims-vgpu.patch`；
   - 在 `gpu/host/gpu-host.cpp` 增加 `--probe-caps` 单次 JSON 自检选项。
3. **依赖 G4 小米 18 Fold 真机首探**：
   - 拿到真机后第一时间运行 W2-7 探针确认 Mali-G2-Ultra-NX 的 `VK_EXT_robustness2`、`VK_EXT_attachment_feedback_loop_layout`、`maxPerStageDescriptorUpdateAfterBindSampledImages`（是否 `>= 327,680`）与 `R32_SFLOAT` blend 实测值，决定默认锁定 L0、L0.5（Shadow-Image）还是 L1（Mali-Safe）。
应用进程启动时为 L0。GPU host 启动失败可在同次启动中递进到 L1、L2。已运行的客体遇到故障时记录下一次正常启动的档位，避免自动重启触发客体文件写入。设置页重置只影响内存，应用进程重启后恢复 L0。

## 阶段 4 实测后的裁决（Mali 驱动 56.0.0）

阶段 3 归档的 gpu-probe.txt 显示，创建 Metal 默认设备时运行库拒绝了 Mali-G2-Ultra-NX MC16，明确列出下表三项，随后 gpu-host 输出 status 5。日志记录的渲染平面和完成回调都是零。它能证明设备筛选失败，尚不能判定 SpringBoard 或 QuartzCore 的实际启动着色器用到了哪一项。三项都是当前运行库的硬门槛，具体 Metal 绘制是否需要则取决于管线。[固定版本的运行库门槛](https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan-runtime/src/floor.rs#L669-L702)

| 缺失项 | 何时需要 | 去掉检查的后果 |
|---|---|---|
| shaderClipDistance | 顶点或细分后顶点着色器输出 Metal clip_distance 时，由硬件按用户裁剪平面切割图元。翻译器 stage_io/plan.rs 在能力缺失时拒绝这种输出 | 普通全屏三角形可以不用。直接删输出会把应裁掉的部分画出来。片元 discard 对边缘、多重采样、深度或着色器副作用未证明等价 |
| shaderTessellationAndGeometryPointSize | 细分求值或几何阶段输出点大小时需要。普通顶点阶段写点大小有独立规则。band.rs 的线段转换在此特性可用且顶点输出 PointSize 时才转发 | 三角形或无可观察点大小的管线可逐条处理。客体要求非单位点大小的点绘制若被固定为 1，会改变覆盖范围 |
| vertexPipelineStoresAndAtomics | 顶点管线执行可见存储或原子更新时需要。requirements/mod.rs 根据执行阶段记录特性，serialize/non_writable.rs 可为只读资源标记 NonWritable | 只读顶点取数可以不用。删去真实的写入会损坏后续读取的缓冲区；移到计算阶段还须证明索引重复、实例、执行次数、同步和原子语义一致 |

代码依据见 [裁剪输出](https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan/src/lower/stage_io/plan.rs#L165)、[点大小转发](https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan/src/pipeline/link/band.rs#L275)、[分阶段存储](https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan/src/spirv/requirements/mod.rs#L456) 和 [只读资源处理](https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan/src/spirv/serialize/non_writable.rs)。

| 方案 | 适用条件与建议 |
|---|---|
| 放宽探针并模拟或剔除 | 仅弱化设备创建门槛不能保证 GPU 正确出画面。只可剔除已证明无可观察影响的操作；完整模拟需验证像素和缓冲区结果，当前不作为默认方案 |
| 翻译层按管线降级 | 建议作为 GPU 恢复方向。以实际设备能力编译，先允许无依赖管线，逐条拒绝未实现的语义。要取得客体代表性管线、验证生成的 SPIR-V，并设计失败后如何重建渲染状态。当前没有逐管线 CPU 接管的验证结果 |
| 维持 CPU 回退 | 本版采用。对上述硬缺项，L1 的空描述符、混合格式和合成开关均无法补齐。初始引导的探测进程明确拒绝后，GpuWatch 直接进内存 L2，同进程的下一次客体启动省去无效重试。超时、宿主缺失、其他拒绝和失效探测不触发这条规则；重置或进程重启后可重新评估 |

**primary.prof。** Android ART 管理 /data/misc/profiles/cur/0/dev.idroid.panel/primary.prof。普通应用没有受支持的应用设置可以保证 ART 永不创建或更新它。manifest 的 profileable 控制外部性能分析访问，停用 AndroidX ProfileInstaller 只影响基线配置文件的安装。阶段 3 观察到读写打开，具体写入调用尚未捕获。本次仅核对结论。[Android profileable](https://developer.android.com/guide/topics/manifest/profileable-element) · [ART 编译配置](https://source.android.com/docs/core/runtime/configure)

### 阶段 5A 的按管线准入

型号 2608BPX34C 的引导探针和 L0 host 设置 IDROID_PIPELINE_CAPS=1。创建设备时允许缺少 shaderClipDistance、shaderTessellationAndGeometryPointSize、vertexPipelineStoresAndAtomics，翻译器只收到硬件真正启用的能力。render.rs 在构造 Vulkan 管线前核对编译产物的 requirements。需要缺失操作的管线仍可失败，现有 GpuWatch 根据宿主故障选下一启动档位。L1 保留严格门槛。探针启动成功仅证明设备创建成功，Mali 是否呈现 SpringBoard 首帧仍需验证。
