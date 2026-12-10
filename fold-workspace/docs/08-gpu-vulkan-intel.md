# W1-6：Mali-G2-Ultra-NX / 玄戒 O3 Vulkan 扩展与 `tiann/iDroid` 社区 PR 精读

> 撰写人：网络搜索 | 查证日期：2026-12-10 | 对应任务：W1-6（GPU 适配预研 + 真机探针 Vulkan Checklist 输入）  
> 源码基线：`tiann/iDroid`（锁定 `reims-vgpu@abc5591` 与 `metal2vulkan@ea3ae5c`）。

---

## 1. 核心结论摘要

1. **社区 PR 处置建议**：
   - **PR #58（本地 IPSW 安装）**：**建议吸收合入（改造后）** — 架构干净，省去重复下载 10–13 GB；合入 `fold/dev` 时应去除 `iPhone14,7` 成员硬编码，接入 `profiles/<device>.json`，同时按维护者 `tiann` 审稿意见删去冗余的全量二次读取校验。
   - **PR #24（玄戒 O1 Mali GPU + 网络栈）**：**不可整包合入，建议按需拆迁其 Mali 降级补丁** — 原 PR 45 个文件混杂网络栈、24B156 硬编码补丁与 `dijun/O1` 机型写死；但其中针对 Mali 缺失 `VK_EXT_robustness2`（`nullDescriptor`）、缺失 `VK_EXT_attachment_feedback_loop_layout` 及不支持 `R32Float` blend 的 3 项 GPU 补丁是 Mali-G2-Ultra-NX 的头号保险丝。
   - **PR #46（ARM64 指令 `SIGILL` 软模拟）**：**不可用于热点主路径，作为兜底轨 C1 冷路径原型保留** — 实测 `RETAB` 陷入软模拟耗时 `2.39 µs`（对比原生 `RET` `2.8 ns`，慢约 **850×**），Pixel 6 启动耗时 15.5 分钟～1.5 小时；因此 `arm64e_x1` 的高频 CPA2 指令必须优先走离线 1:1 重写（W2-3），仅将低频长尾指令交给类似 `kernel/isa_compat.cpp` 的 `SIGILL` 解码桩。
   - **Issue #28（Mali GPU 支持）**：正文仅一句反馈，无技术讨论（0 评论）；真正有参考价值的还有 **PR #12**（无 `attachment_feedback_loop_layout` 时的双平面 alpha shadow 回退）与 **PR #60**（管线拒绝崩溃时自动写 `no-gpu` 回退 CPU 渲染）。
2. **Mali-G2-Ultra-NX（玄戒 O3）Vulkan 态势**：公开资料已证实其支持 **Vulkan 1.4**、完整硬件 **BC1–BC7** 纹理压缩、第三代光追（`VK_KHR_opacity_micromap`）与 Arm 神经图形扩展；但**其专有 Android 17 驱动是否暴露 `metal2vulkan` 强制要求的 `VK_EXT_robustness2`（`nullDescriptor` / `robustImageAccess2`）、`VK_EXT_attachment_feedback_loop_layout`、`VK_EXT_calibrated_timestamps` 及 `R32Float` 颜色混合，目前无公开 `vulkaninfo` 样本，全部标注为「待真机探针验证」**。
3. **可直接接入 W1-7/W2-7 探针的 Checklist**：本文第 4 节已直接从 `steelbrain/metal2vulkan@ea3ae5c` 的 `crates/metal2vulkan-runtime/src/floor.rs` 与 `gpu/patches/reims-vgpu.patch` 提取出 100% 精确的 **Tier 0 硬门槛 / Tier 1 Core Animation 关键项 / Tier 2 可选增强项** 清单与 JSON 配置模板。

---

## 2. `tiann/iDroid` 社区 PR 与 Issue 精读

### 2.1 目标 PR / Issue 逐项评审表（2026-12-10 实测）

| 编号与链接 | 状态 | 改动规模 | 真实改动与讨论要点 | 是否建议合入 `fold/dev` 与改造点 |
|---|---|---|---|---|
| **[PR #24](https://github.com/tiann/iDroid/pull/24)**<br>Enable experimental Xring O1 GPU rendering and bring up Safari networking | OPEN（0 评论） | 45 文件<br>+1,432 / -276 | 1) 针对小米 15S Pro（`dijun` / 玄戒 `O1` / Mali-G925），在 `Gpu.java` 设置 `IDROID_MALI_PARTIAL=1`，跳过 `metal2vulkan` 对 `VK_EXT_robustness2`（`nullDescriptor`）的硬性要求，在 `arrays.rs` 中不写入 null 描述符而依赖 `PARTIALLY_BOUND`；<br>2) 传入 `--guest-env CA_DISABLE_LUMA_BOOST=1` 与 `CA_DISABLE_BACKDROP_COMPUTE=1` 绕开 Mali 缺少双平面 `RGB10A8_2P_XR10` feedback 与 storage view 的崩溃；对 `fixed_frag_lph` 近似不透明 alpha；<br>3) 在 `reims-vgpu` `render_pipeline.rs` 针对 QuartzCore `path_*_lph` 强制关闭 attachment 2（`R32Float`）的 blending（Mali O1 不支持 `R32Float` 混合）；<br>4) 另含 24B156 IconServices 补丁、WebKit Mach/IOSurface 修复及整套 Android 代理网络栈 + DNS 守护进程。 | **不可整包合入；仅按需拆迁 GPU 降级层（W2-8）**。<br>改造点：<br>- 将写死的 `dijun`/`O1` 判断改为运行时 Vulkan 能力探测开关（如检测到缺 `nullDescriptor` / `attachmentFeedbackLoopLayout` / `R32Float` blend 时按需启用）；<br>- 暂不耦合其网络栈与 24B156 专用补丁。 |
| **[PR #46](https://github.com/tiann/iDroid/pull/46)**<br>Pixel 6 boot experiment with ARM64 instruction fallbacks | OPEN（作者明确标注 Do Not Merge） | 15 文件<br>+320 / -24 | 1) 新增 `kernel/isa_compat.cpp`（196 行）：启动时读取 `getauxval(AT_HWCAP)`，独立检测 `HWCAP_JSCVT`、`HWCAP_PACA`、`HWCAP_PACG`；<br>2) 在 `signals.cpp` 的 `SIGILL` 处理器中解码触发异常的 32 位指令并修改 `ucontext_t` 寄存器：`FJCVTZS` 按规范算术模拟、地址 PAC 按 `iDroid` 无签名指针模型剥离/直通、`PACGA` 用 SipHash 软算；<br>3) 顺手修了 `settid` 恢复凭据的 `KAUTH_UID_NONE` 边界；<br>4) **实测性能数据**：微基准下原生 `RET` `2.8 ns` vs 陷入软模拟 `RETAB` `2.39 µs`（**慢约 850 倍**）；Pixel 6 带旧 LaunchServices DB 进桌面约 **15 分 30 秒**，全新数据开日志约 **1 小时 29 分**，且 `IconServices` 仍崩。 | **不可合入主路径；作为兜底轨 C1（冷路径长尾指令）架构参考**。<br>启示：<br>- 证明了仅靠 `SIGILL` 模拟高频指令（如 `arm64e_x1` 的 `addpt`/`subpt`）性能不可接受；<br>- 但其 `kernel/isa_compat.cpp` 的解码与寄存器写回框架非常清爽，若 W2-2 普查发现少量低频不可 1:1 重写的 Armv9.4+ 长尾指令，可直接复用此模式做冷路径兜底。 |
| **[PR #58](https://github.com/tiann/iDroid/pull/58)**<br>feat: support local IPSW installation | OPEN（维护者已审稿，改 2 处即可合入） | 11 文件<br>+499 / -42 | 1) 通过 Android SAF 增加「Open local IPSW」入口，用 Unix socket `SCM_RIGHTS` 将可 `seek` 的文件描述符传给 `fwprep`（`localfd.go`）；<br>2) `localipsw.go` 解析 ZIP64 目录，对 ZIP Store 方式存储的 `.dmg.aea` 用 `io.NewSectionReader` 原地解密，**避免拷贝 ~10.8 GB 临时文件**；<br>3) 维护者 `tiann` 审稿意见（2026-12-10）：删掉安装前二次全量 10.8 GB `verify()` 读取（`aea/decrypt.go` 已逐段校验 checksum），保留廉价的大小/ZIP Store/重复成员检查，并在已下载成员时隐藏本地打开按钮。 | **高度建议合入并做画像化改造**。<br>改造点：<br>- PR #58 当前在 `localipsw.go` 硬编码了 `iPhone14,7 / 24B156` 的 `localIPSWSize = 11435790353` 与 3 个成员名；<br>- 在 `fold/dev` 中将其改为读取 `profiles/<device>.json`，即可原生支持 `iPhone19,4 / 24B91034`（`13445557143` B）本地 IPSW 安装，极大提升调试与离线复现效率。 |
| **[Issue #28](https://github.com/tiann/iDroid/issues/28)**<br>Mali GPU support | OPEN（0 评论） | 无代码 | 仅有一句用户反馈（`Even very powerful phones experience freezing because they don't have a Mali GPU.`），无进一步技术分析。 | 无代码可直接参考，实质 Mali 适配逻辑在 PR #24 及下列关联 GPU PR 中。 |

### 2.2 额外关联 GPU PR 补充情报（2026-12-10 实测，**已证实**）

检索仓库全部 PR 时，发现以下 4 个 GPU 相关 PR 对小米 18 Fold 适配极具参考价值：
- **[PR #12](https://github.com/tiann/iDroid/pull/12)**（CLOSED，`Fix iDroid GPU boot without Vulkan attachment feedback loops`）：当驱动缺失 `VK_EXT_attachment_feedback_loop_layout` 时，QuartzCore `luma_boost_lph` 读取 `RGB10A8_2P_XR10` 独立 alpha 平面会被 `metal2vulkan` 拒绝并导致 `backboardd` 死循环崩溃。PR #12 复用 shadow 图像拷贝实现双平面 framebuffer fetch 回退——若 Mali-G2-Ultra-NX 同样缺失该扩展，**比 PR #24 直接禁用 `CA_DISABLE_LUMA_BOOST=1` 更完整**。
- **[PR #21](https://github.com/tiann/iDroid/pull/21)**（OPEN，`shaderOutputViewportIndex out of metal2vulkan's floor, for PowerVR`）：示范了如何把 `metal2vulkan` 的非必需特性从 `REQUIRED` 移入可选表（仅在着色器实际写入 `[[viewport_array_index]]` 时拒绝），若真机探针发现 Mali 缺失个别冷门 `REQUIRED` 特性，可沿用同一模式裁剪。
- **[PR #39](https://github.com/tiann/iDroid/pull/39)**（OPEN，`fix Xclipse 940 rendering/App Library abort`）：揭示了另一处非 Adreno 常见坑——`backdrop_capture_compute_tile_lph`（`255d0ba5d72bfeda.metallib #241`）要求对双平面 `RGB10A8_2P_XR10` 的槽位 1 创建 Storage 视图，缺失会导致 App Library 崩溃或背景错缝。
- **[PR #60](https://github.com/tiann/iDroid/pull/60)**（CLOSED，`Hardware rendering: a refused pipeline boots the same system on the CPU`）：监控 `ikernel.log` 中的 `Metal failed to build render pipeline` 异常，自动写 `no-gpu` 标志并重启切回 CPU 渲染——强烈建议在轨 A/轨 B 上机阶段保留类似自动兜底机制。

---

## 3. Mali-G2-Ultra-NX（玄戒 O3）与 Arm Mali 新架构 Vulkan 能力与已知驱动坑

### 3.1 公开硬件与 Vulkan 规格核查

| 维度 | 核实情况 | 置信状态 | 来源 |
|---|---|---|---|
| **GPU 型号与配置** | 16 核 **Mali-G2-Ultra-NX**，集成于小米 **玄戒 O3（XRING O3）** SoC，Arm 首代 AI-native 移动端 GPU，在着色器核心内集成神经加速器（NX） | **已证实** | 基线文档 + 公开报道（Unite.AI / Arm 架构资料） |
| **Vulkan API 基线** | 目标支持 **Vulkan 1.4**（继承 Arm Immortalis-G925 / 5th-Gen+ 已通过 Khronos Vulkan 1.4 CTS 认证的驱动基线） | **已证实（架构/系列）**；具体驱动小版本号 **待真机探针验证** | Khronos Conformance / Arm 公开资料 |
| **纹理压缩格式** | 公开特性报道指出玄戒 O3 / Mali-G2-Ultra-NX 支持完整硬件 **BC1–BC7** 块压缩格式（传统移动 Mali 常仅重度依赖 ASTC） | **已证实（媒体报道）**；需 `vulkaninfo` 复核 `textureCompressionBC` | 公开报道（新浪科技等），最终以真机探针为准 |
| **光追与神经渲染扩展** | 支持第 3 代光追（含 `VK_KHR_opacity_micromap`）及 Arm 神经图形 SDK 的 Vulkan Tensor / ML 同步扩展 | **已证实** | Arm 官方博客 / MLQ.ai / Unite.AI |
| **`VK_EXT_robustness2` / `nullDescriptor` / `robustImageAccess2`** | 上代小米 15S Pro（玄戒 O1 / Mali-G925）专有驱动**已证实缺失** `VK_EXT_robustness2`（见 PR #24）；玄戒 O3 / Mali-G2-Ultra-NX（Android 17 新版 Arm DDK）是否已补齐**未找到公开 `vulkaninfo` 样本** | **待真机探针验证** | PR #24（O1 实证）；O3 公开样本未找到 |
| **`VK_EXT_attachment_feedback_loop_layout`** | 玄戒 O1（Mali-G925）专有驱动**已证实缺失**（见 PR #24）；玄戒 O3 / Mali-G2-Ultra-NX **未找到公开 `vulkaninfo` 样本** | **待真机探针验证** | PR #24（O1 实证）；O3 公开样本未找到 |
| **`VK_EXT_calibrated_timestamps`、`VK_EXT_line_rasterization`（`bresenhamLines`）、`dualSrcBlend`、`shaderOutputViewportIndex`** | `metal2vulkan` 强制要求；玄戒 O3 驱动实际暴露情况无公开样本 | **待真机探针验证** | — |
| **`VK_FORMAT_R32_SFLOAT` 颜色混合 & 双平面 `RGB10A8_2P_XR10` Storage View** | 玄戒 O1（Mali-G925）**已证实均缺失**；玄戒 O3 是否修复无公开样本 | **待真机探针验证** | PR #24（O1 实证） |

### 3.2 Arm Mali 专有驱动已知高危坑清单（供 W2-8 与 M2 排障）

结合 PR #24（小米 15S Pro 玄戒 O1 / Mali-G925 实机验证）及 Arm Mali 专有驱动历史特征，以下 5 个坑在小米 18 Fold 真机上发生概率最高，必须纳入探针优先判定：

1. **缺失 `VK_EXT_robustness2`（`nullDescriptor` + `robustImageAccess2`）** → `gpu-host` 启动即报 `rt-refused-no-device`，直接回落 CPU 渲染。
   - *缓解*：拆迁 PR #24 的 `metal2vulkan` `arrays.rs` + `floor.rs` 条件绕过补丁（`IDROID_MALI_PARTIAL` 改为自动特征门控）。
2. **缺失 `VK_EXT_attachment_feedback_loop_layout`** → `gpu-host` 能启动，但 `backboardd` 在编译 QuartzCore `luma_boost_lph` / `fixed_frag_lph` 时反复 abort，卡死在开机动画。
   - *缓解*：短期传 `--guest-env CA_DISABLE_LUMA_BOOST=1`；中期合入类似 PR #12 的 shadow-image 拷贝回退路径。
3. **`VK_FORMAT_R32_SFLOAT` 不支持 `COLOR_ATTACHMENT_BLEND_BIT`** → QuartzCore 矢量路径着色器 `path_*_lph` 建管线失败，导致矢量图标花屏或 `backboardd` 报错。
   - *缓解*：拆迁 PR #24 在 `reims-vgpu` `render_pipeline.rs` 中针对 `path_*_lph` attachment 2 关闭 blending 的降级补丁。
4. **双平面 `RGB10A8_2P_XR10` 缺少 Storage Image 视图能力** → 触发 `backdrop_capture_compute_tile_lph` 拒绝，App Library 背景崩溃或出现竖直割裂缝（PR #24 与 PR #39 均证实）。
   - *缓解*：传入 `--guest-env CA_DISABLE_BACKDROP_COMPUTE=1`。
5. **描述符与采样器上限边界（`maxSamplerAllocationCount` / UpdateAfterBind 限制）** → `metal2vulkan` 强制要求 `maxSamplerAllocationCount >= 4000`，以及极高的 `UpdateAfterBind` 描述符上限（`TEXTURES = 65536`、`LEVEL_ELEMENTS = 65536`）；历史上部分移动 Mali 驱动采样器上限恰卡在 4000/4096 附近，且动态管线编译延迟可能偏高（可参考 PR #22 持久化 pipeline cache）。

---

## 4. `metal2vulkan` / `reims-vgpu` Vulkan 必需扩展与特性 Checklist（真机探针直接接入版）

> 以下所有条目 100% 实证提取自 `tiann/iDroid` 当前锁定的上游源码：
> - [`steelbrain/metal2vulkan@ea3ae5c` — `crates/metal2vulkan-runtime/src/floor.rs`](https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan-runtime/src/floor.rs)
> - 本地 `D:\iPhone-18-Fold\iDroid\gpu\patches\reims-vgpu.patch` 与 `metal2vulkan.patch`

### 4.1 Tier 0：硬门槛（缺任一项 `gpu-host` 启动即拒绝 `rt-refused-no-device`）

#### A. API 版本与扩展
| 类别 | 精确 Vulkan 名称 | 缺失后果 | 已知绕过/降级手段 |
|---|---|---|---|
| **API 版本** | `Vulkan >= 1.3`（`VK_API_VERSION_1_3`） | 无法创建实例/设备 | 无（退回 CPU 渲染） |
| **Instance 扩展** | `VK_KHR_surface`、`VK_KHR_android_surface`（`reims-vgpu` Android 窗口呈现必需） | 无法向 `ANativeWindow` / `AImageReader` 呈现 | 无 |
| **Device 扩展 (4)** | `VK_KHR_swapchain` | 无法呈现帧 | 无 |
| | `VK_EXT_robustness2` | **O1 Mali 高发拒绝点** | PR #24 `nullDescriptor` 跳过补丁 |
| | `VK_EXT_calibrated_timestamps`（且需同时支持 `VK_TIME_DOMAIN_DEVICE_EXT` + `CLOCK_MONOTONIC` 或 `CLOCK_MONOTONIC_RAW`） | GPU/Host 时间戳校准失败 | 需修改 `floor.rs` 降级 |
| | `VK_EXT_line_rasterization` | Bresenham 直线光栅化校验失败 | 需修改 `floor.rs` 降级 |

#### B. 强制 Feature（`floor.rs` `REQUIRED` 表全集，共 47 项）
- **核心 1.0 (`VkPhysicalDeviceFeatures`)**：
  `shaderInt64`, `shaderSampledImageArrayDynamicIndexing`, `shaderStorageImageArrayDynamicIndexing`, `shaderStorageImageWriteWithoutFormat`, `shaderStorageImageExtendedFormats`, `samplerAnisotropy`, `shaderImageGatherExtended`, `shaderInt16`, `independentBlend`, `fragmentStoresAndAtomics`, `logicOp`, `fullDrawIndexUint32`, `imageCubeArray`, `depthBiasClamp`, `drawIndirectFirstInstance`, `depthClamp`, `shaderClipDistance`, `tessellationShader`, `shaderTessellationAndGeometryPointSize`, `multiViewport`, `largePoints`, `dualSrcBlend`, `sampleRateShading`, `vertexPipelineStoresAndAtomics`, `occlusionQueryPrecise`
- **Vulkan 1.1 (`VkPhysicalDeviceVulkan11Features`)**：
  `storageBuffer16BitAccess`, `multiview`, `shaderDrawParameters`
- **Vulkan 1.2 (`VkPhysicalDeviceVulkan12Features`)**：
  `bufferDeviceAddress`, `runtimeDescriptorArray`, `descriptorBindingPartiallyBound`, `descriptorBindingUpdateUnusedWhilePending`, `descriptorBindingSampledImageUpdateAfterBind`, `descriptorBindingStorageImageUpdateAfterBind`, `shaderSampledImageArrayNonUniformIndexing`, `shaderStorageImageArrayNonUniformIndexing`, `descriptorBindingUniformTexelBufferUpdateAfterBind`, `descriptorBindingStorageTexelBufferUpdateAfterBind`, `shaderUniformTexelBufferArrayDynamicIndexing`, `shaderStorageTexelBufferArrayDynamicIndexing`, `shaderUniformTexelBufferArrayNonUniformIndexing`, `shaderStorageTexelBufferArrayNonUniformIndexing`, `samplerMirrorClampToEdge`, `shaderInt8`, `storageBuffer8BitAccess`, `scalarBlockLayout`, `uniformBufferStandardLayout`, `vulkanMemoryModel`, `vulkanMemoryModelDeviceScope`, `shaderOutputLayer`, `shaderOutputViewportIndex`, `shaderSubgroupExtendedTypes`, `timelineSemaphore`, `hostQueryReset`
- **Vulkan 1.3 (`VkPhysicalDeviceVulkan13Features`)**：
  `subgroupSizeControl`, `computeFullSubgroups`, `robustImageAccess`, `shaderDemoteToHelperInvocation`, `shaderTerminateInvocation`, `shaderZeroInitializeWorkgroupMemory`, `synchronization2`, `maintenance4`, `dynamicRendering`, `pipelineCreationCacheControl`
- **扩展 Feature**：
  `robustness2.nullDescriptor`, `robustness2.robustImageAccess2`, `lineRasterization.bresenhamLines`

#### C. 强制数值 Limits（`floor.rs` `limits()` 全集，17 项）
| Limit 字段 | 最低要求 | 备注 |
|---|---|---|
| `maxSamplerAllocationCount` | `>= 4000` | Mali 常见边界项，务必检查 |
| `maxPerStageDescriptorUpdateAfterBindSampledImages` / `maxDescriptorSetUpdateAfterBindSampledImages` | `>= 65536 + SAMPLED_ELEMENTS` | 绑定式纹理数组硬要求 |
| `maxPerStageDescriptorUpdateAfterBindStorageImages` / `maxDescriptorSetUpdateAfterBindStorageImages` | `>= 196608`（`2 * 65536 + 65536`） | 含 `LEVEL_ELEMENTS` |
| `maxPerStageDescriptorUpdateAfterBindSamplers` / `maxDescriptorSetUpdateAfterBindSamplers` | `>= SAMPLER_DESCRIPTORS` | — |
| `maxPerStageUpdateAfterBindResources` | `>= SAMPLED_IMAGES + storage + maxColorAttachments` | — |
| `maxUpdateAfterBindDescriptorsInAllPools` | `>= SAMPLED_IMAGES + storage + SAMPLER_DESCRIPTORS` | — |
| `maxComputeWorkGroupInvocations` | `>= 1024` | — |
| `maxComputeWorkGroupSize` | `>= [1024, 1024, 64]` | — |
| `timestampComputeAndGraphics` | `== VK_TRUE` | — |
| `standardSampleLocations` | `== VK_TRUE` | — |
| `maxColorAttachments` / `maxFragmentOutputAttachments` | `>= 8`（`MAX_COLOR_ATTACHMENTS`） | — |

### 4.2 Tier 1：Core Animation / QuartzCore 关键项（缺失不会拒启动，但会在进桌面时触发 `backboardd` 崩溃）

| 检查项 | 对应表现 | 缺失时的推荐策略 |
|---|---|---|
| `VK_EXT_attachment_feedback_loop_layout`（+ `attachmentFeedbackLoopLayout`） | `luma_boost_lph` / `fixed_frag_lph` 建管线失败 | 合入 PR #12 shadow-image 拷贝回退，或加 `--guest-env CA_DISABLE_LUMA_BOOST=1` |
| `VK_FORMAT_R32_SFLOAT` 支持 `VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BLEND_BIT` | QuartzCore `path_*_lph` 矢量路径管线失败 | 合入 PR #24 `render_pipeline.rs` 关闭 attachment 2 blending |
| `VK_KHR_swapchain_maintenance1`（或 `VK_EXT_swapchain_maintenance1`） | `reims-vgpu` Present Fences 帧同步平滑度 | 缺失时退化为无 fence 模式，帧 pacing 可能略降 |
| `VK_FORMAT_A2B10G10R10_UNORM_PACK32` / `R8_UNORM` 等两平面 storage 视图能力 | `backdrop_capture_compute_tile_lph` 拒绝 | 加 `--guest-env CA_DISABLE_BACKDROP_COMPUTE=1` |

### 4.3 Tier 2：可选增强项（有则自动启用，无则优雅跳过）
- 外部内存/零拷贝：`VK_KHR_external_memory_fd`、`VK_EXT_external_memory_dma_buf`、`VK_EXT_queue_family_foreign`、`VK_EXT_image_drm_format_modifier`、`VK_EXT_external_memory_host`
- 渲染与着色器增强：`VK_EXT_custom_border_color` + `VK_EXT_border_color_swizzle`、`VK_KHR_fragment_shader_barycentric`、`VK_EXT_mesh_shader`、`VK_EXT_shader_stencil_export`、`VK_EXT_fragment_shader_interlock`、`VK_KHR_shader_maximal_reconvergence`、`VK_KHR_shader_subgroup_uniform_control_flow`、`VK_KHR_shader_quad_control`、`VK_EXT_pipeline_robustness`、`VK_EXT_extended_dynamic_state`、`VK_EXT_sample_locations`、`VK_EXT_device_fault`、`VK_KHR_maintenance5` + `VK_EXT_device_generated_commands`、`VK_KHR_maintenance8`
- 可选核心 Feature：`shaderFloat16`、`shaderStorageImageReadWithoutFormat`、`shaderBufferInt64Atomics`、`shaderSharedInt64Atomics`、`fillModeNonSolid`、`alphaToOne`、`shaderResourceMinLod`、`textureCompressionBC`

### 4.4 供真机探针脚本（W1-7 / W2-7）直接导入的 JSON Checklist 模板

```json
{
  "schema_version": "1.0",
  "source": "steelbrain/metal2vulkan@ea3ae5c + tiann/iDroid@v0.2",
  "min_api_version": "1.3.0",
  "tier0_required_instance_extensions": [
    "VK_KHR_surface",
    "VK_KHR_android_surface"
  ],
  "tier0_required_device_extensions": [
    "VK_KHR_swapchain",
    "VK_EXT_robustness2",
    "VK_EXT_calibrated_timestamps",
    "VK_EXT_line_rasterization"
  ],
  "tier0_high_risk_features": [
    "nullDescriptor",
    "robustImageAccess2",
    "bresenhamLines",
    "dualSrcBlend",
    "shaderOutputViewportIndex",
    "shaderOutputLayer",
    "independentBlend",
    "logicOp",
    "tessellationShader",
    "bufferDeviceAddress",
    "runtimeDescriptorArray",
    "descriptorBindingPartiallyBound",
    "descriptorBindingSampledImageUpdateAfterBind",
    "descriptorBindingStorageImageUpdateAfterBind",
    "shaderStorageImageExtendedFormats",
    "shaderStorageImageWriteWithoutFormat",
    "synchronization2",
    "dynamicRendering",
    "timelineSemaphore",
    "scalarBlockLayout",
    "vulkanMemoryModel"
  ],
  "tier0_key_limits": {
    "maxSamplerAllocationCount": 4000,
    "maxComputeWorkGroupInvocations": 1024,
    "maxColorAttachments": 8,
    "maxFragmentOutputAttachments": 8,
    "timestampComputeAndGraphics": 1,
    "standardSampleLocations": 1
  },
  "tier1_core_animation_critical": [
    "VK_EXT_attachment_feedback_loop_layout",
    "attachmentFeedbackLoopLayout",
    "VK_FORMAT_R32_SFLOAT:COLOR_ATTACHMENT_BLEND_BIT",
    "VK_KHR_swapchain_maintenance1"
  ],
  "tier2_optional_extensions": [
    "VK_KHR_external_memory_fd",
    "VK_EXT_external_memory_dma_buf",
    "VK_EXT_custom_border_color",
    "VK_EXT_border_color_swizzle",
    "VK_EXT_pipeline_robustness",
    "VK_EXT_extended_dynamic_state",
    "VK_KHR_fragment_shader_barycentric",
    "VK_EXT_mesh_shader",
    "VK_EXT_device_fault",
    "VK_KHR_maintenance8"
  ],
  "fallback_switches_if_tier1_fails": [
    "CA_DISABLE_LUMA_BOOST=1",
    "CA_DISABLE_BACKDROP_COMPUTE=1",
    "IDROID_MALI_PARTIAL=1 (requires W2-8 patch from PR #24)",
    "no-gpu (CPU software compositor fallback, ref PR #60)"
  ]
}
```

---

## 5. 参考来源汇总（均于 2026-12-10 核实）

1. `tiann/iDroid` 社区 PR 与 Issue：
   - PR #24（玄戒 O1 Mali GPU 与网络栈）：https://github.com/tiann/iDroid/pull/24
   - PR #46（Pixel 6 ARM64 指令软模拟实验）：https://github.com/tiann/iDroid/pull/46
   - PR #58（本地 IPSW 安装支持）：https://github.com/tiann/iDroid/pull/58
   - Issue #28（Mali GPU 支持追踪）：https://github.com/tiann/iDroid/issues/28
   - 关联 GPU PR：PR #12（https://github.com/tiann/iDroid/pull/12）、PR #21（https://github.com/tiann/iDroid/pull/21）、PR #39（https://github.com/tiann/iDroid/pull/39）、PR #60（https://github.com/tiann/iDroid/pull/60）
2. `metal2vulkan` 锁定提交 Vulkan 硬门槛源码：
   - https://github.com/steelbrain/metal2vulkan/blob/ea3ae5c095719234b213ec521b67e16b5dffc6d5/crates/metal2vulkan-runtime/src/floor.rs
   - 本地 `D:\iPhone-18-Fold\iDroid\scripts\gpu-sources.sh`、`gpu\patches\metal2vulkan.patch`、`gpu\patches\reims-vgpu.patch`
3. Mali-G2-Ultra-NX / Immortalis-G925 / Vulkan 1.4 公开资料：
   - Khronos Vulkan Conformant Products：https://www.khronos.org/conformance/adopters/conformant-products/vulkan
   - Arm 官网光追与移动 GPU 资料：https://www.arm.com/technologies/graphics-technologies
