# W2-4：`V68AP`（iPhone Duo）DeviceTree 与内核实证提取及 IOKit 依赖分析（G3 决策门核心输入）

> 撰写人：网络搜索 | 查证日期：2026-12-10 | 对应任务：W2-4（决策门 G3 输入）  
> 实证来源：通过 `D:\iPhone-18-Fold\tools\ipsw\ipsw.exe`（`blacktop/ipsw v3.1.761`）经 HTTP Range 远程直取官方 Apple CDN 固件成员，并对照只读基线源码 `D:\iPhone-18-Fold\iDroid\`（`tools/fwprep/registry.go`、`kernel/iokit.cpp`、`kernel/bsd_sysctl.cpp`、`profiles/v68ap-19,4.json`）。  
> **置信标注原则**：文中所有数值与节点名均直接提取自实测解包产物；尚未解包 `24B91034` DSC 的 QuartzCore 补丁偏移与真机运行时行为明确标注为「待 W2-2 / 真机验证」。

---

## 1. 一句话结论与 G3 决策门初步建议

**G3（V68AP 硬件依赖门）初步建议：有条件通过（CONDITIONAL PASS）——`V68AP` 未发现不可绕过的硬件启动硬死锁，可立即放行 Wave 2B（W2-2 `arm64e_x1` 指令普查与 DSC 解包），待 W2-2 补齐 QuartzCore 补丁偏移与 Slide Info 版本后正式签发 G3 PASS。**

核心依据（均已实证）：
1. **内核版本与架构实证修正**：`kernelcache.release.v6x-pandia` 实测 XNU 版本为 `Darwin Kernel Version 27.2.0: Tue Oct 13 23:50:12 PDT 2026; root:xnu-13432.52.2~7/RELEASE_ARM64_T8160`（注意：`profiles/v68ap-19,4.json` 此前猜测的 `RELEASE_ARM64E_X1` 须更正为 **`RELEASE_ARM64_T8160`**）。
2. **双屏与折叠物理参数 100% 实证闭环**：V68AP DeviceTree 完整暴露双内部显示管线（外屏 `disp0` / `product/display0` = **`1398×2034 @460 PPI`**，右上 `Jindo` 单孔；内折屏 `dispsec` / `product/display1` = **`1878×2670` 有效区（横屏 `2670×1878`，`canvas 2007×2853`）`@430 PPI`**，含 `BlankableRR` 屏下摄像头与 `Fold` 折痕坐标 `[0, 1335, 1878, 0]`）。
3. **无 Face ID / Pearl 硬阻塞**：V68AP 移除了 `pearl-camera`（Face ID），改用侧键 Touch ID（`arm-io/spi1/mesa`），且 `iDroid` 现有 `AppleKeyStore`（无密码已解锁态）与 `mobileactivationd` hactivate 机制均可无缝绕过生物识别。
4. **3 处需重点处理的 V68AP 专属差异**（均为可控软件工程项，非硬阻塞）：
   - **双屏 / 铰链软模拟**：`disp0` + `dispsec` 与 `HingeAngle` / `AppleClamshellState`（MVP 阶段可先仅挂载单屏验证启动，M3 阶段再扩展双屏热切换）；
   - **Exclave 标志一致性**：V68AP DeviceTree 声明了 `exclaves-enabled = 1` / `has-exclaves = 1` 及多组 `*-exclave-proxy` 节点，而 `ikernel` 在 `bsd_sysctl.cpp:L90` 返回 `kern.exclaves_status = 0xFF (NOT_SUPPORTED)`，须在 `registry.go` 裁剪/置零 Exclave 开关避免守护进程死等；
   - **双无线芯片 / 未知新节点清理**：除已有 `drop(tree, "wlan")`、`drop(tree, "baseband")`、`removed["xART"]` 外，需留意新增 `centauri`（C2/int2 通信芯片节点）和 `filesystems.e-apfs`（已有删除逻辑直接适用）。

---

## 2. 离线提取与解码产物清单

所有产物已按频道规范落盘至 `D:\iPhone-18-Fold\`（未下载 13 GB 全量 IPSW，未写入 C 盘，未修改 `iDroid/` 源码）：

| 类别 | 本地路径 | 精确体积 (Bytes) | 来源 / 生成方式 |
|---|---|---|---|
| **V68AP DeviceTree (IM4P)** | `D:\iPhone-18-Fold\firmware\24B91034\DeviceTree.v68ap.im4p` | `74,522` B | `ipsw extract --remote --dtree` 自 `iPhone19,4_27.2.1_24B91034_Restore.ipsw` |
| **V68AP 内核原始镜像 (IM4P)** | `D:\iPhone-18-Fold\firmware\24B91034\kernelcache.release.v6x-pandia` | `24,016,072` B | `ipsw extract --remote --pattern '^kernelcache\.release\.v6x-pandia$'` |
| **V68AP 解压后内核 (Mach-O)** | `D:\iPhone-18-Fold\firmware\24B91034\kernelcache.release.iPhone19,4` | `78,675,968` B | `ipsw extract --remote --kernel` 自动 LZFSE 解压 |
| **D27AP 对照 DeviceTree (IM4P)** | `D:\iPhone-18-Fold\firmware\24B156\DeviceTree.d27ap.im4p` | `51,568` B | `ipsw extract --remote --dtree` 自 `iPhone14,7_27.2.1_24B156_Restore.ipsw` |
| **V68AP DeviceTree 完整 JSON** | `D:\iPhone-18-Fold\artifacts\devicetree\v68ap.json` | `373,331` B | `ipsw dtree --json`（共 **552** 个节点） |
| **D27AP DeviceTree 完整 JSON** | `D:\iPhone-18-Fold\artifacts\devicetree\d27ap.json` | `200,741` B | `ipsw dtree --json`（共 **344** 个节点） |
| **结构化节点 Diff JSON** | `D:\iPhone-18-Fold\artifacts\devicetree\v68ap-vs-d27ap-diff.json` | — | `audit_devicetree.py` 自动比对（公共 237 / V68 独有 315 / D27 独有 107） |
| **V68AP Kext 完整清单** | `D:\iPhone-18-Fold\artifacts\devicetree\v68ap-kexts.txt` | — | `ipsw kernel kexts`（共 **322** 个内建 Kext） |

> **文件大小小差异说明**：`ipsw extract --dtree` 提取并落盘的 `DeviceTree.v68ap.im4p` 为 `74,522` B（`DeviceTree.d27ap.im4p` 为 `51,568` B），略异于 ZIP 目录中记录的未解压/压缩字段（`74,466` B / `51,588` B，因 IM4P 头提取归一化所致）；在 `profiles/*.json` 校验固件成员大小时应以 IPSW ZIP 中原始 `UncompressedSize` 为准，而 `registry.go` 仅按 DER 头 `0x30` + `IM4P` 解析，二者均可直接读取。

---

## 3. V68AP vs D27AP 硬件基线实证对比

### 3.1 身份、SoC、CPU 与内存

| 维度 | `D27AP`（iPhone 14 / `24B156` 基线） | `V68AP`（iPhone Duo / `24B91034` 实证） | 证据路径（`v68ap.json` / `kernelcache`） |
|---|---|---|---|
| **Product / Model** | `iPhone14,7` / `D27AP` | **`iPhone19,4`** / **`V68AP`** (`product-name`: `iPhone Duo`) | `/device-tree` (`model`, `target-sub-type`, `product/unique-model`) |
| **Target Type** | `D27` | **`V68`** | `/device-tree.target-type` |
| **`compatible`** | `["D27AP", "iPhone14,7", "AppleARM"]` | **`["V68AP", "iPhone19,4", "AppleARM"]`** | `/device-tree.compatible` |
| **DeviceTree Tag / 时间戳** | `EmbeddedDeviceTrees-12661.42.3` (`Tue Oct 13 20:56:50 PDT 2026`) | **`EmbeddedDeviceTrees-12661.52.4`** (`Fri Oct 30 20:51:25 PDT 2026`) | `/device-tree.device-tree-tag`, `time-stamp` |
| **SoC / Chip ID / Board ID** | A15 (`t8110`, `H14`), CPID `0x8110`, BDID `0x0E` | **A20 Pro (`t8160`, `H19`)**, CPID **`0x8160`**, BDID **`0x0E`** | `/device-tree/arm-io` (`arm-io,t8160`, `soc-generation='H19'`); CPID/BDID 模板为 `0`（由 iBoot/registry.go 按 `BuildManifest` 填入 `0x8160`/`0x0E`） |
| **CPU 核心拓扑** | 6 核（4E + 2P，`t8110`） | **6 核（4E + 2P）**：<br>• `cpu0..cpu3`：`cluster-id=0`, `cluster-type='E'`, `apple,sawtooth`, L2 `4 MiB` (`h19a`) / `8 MiB` (`h19p`)<br>• `cpu4..cpu5`：`cluster-id=1`, `cluster-type='P'`, `apple,everest`, L2 `8 MiB` (`h19a`) / `16 MiB` (`h19p`) | `/device-tree/cpus/cpu0..cpu5` |
| **应用架构 / 图形特性集** | `arm64e` / `APPLE8` | **`arm64e.x1`** / **`APPLE11`**（GPU Kext：`com.apple.AGXG19P`） | `/device-tree/product` (`app-macho-architecture`, `graphics-featureset-class`) |
| **兼容设备回退** | `iPhone14,5` | **`iPhone18,3`** | `/device-tree/product.compatible-device-fallback` |
| **内存分级与 Jetsam 上限** | `device-perf-memory-class: 6`（6 GB） | **`device-perf-memory-class: 12`（12 GB）**<br>`kern.max_task_pmem=3376`, `kern.entitled_max_task_pmem=6144`, `kern.memstat_reaper_mb=2410` | `/device-tree/product`, `/device-tree/defaults` |
| **XNU 内核完整版本串** | `Darwin Kernel Version 27.2.0: Tue Oct 13 21:26:30 PDT 2026; root:xnu-13432.42.3~28/RELEASE_ARM64_T8110` | **`Darwin Kernel Version 27.2.0: Tue Oct 13 23:50:12 PDT 2026; root:xnu-13432.52.2~7/RELEASE_ARM64_T8160`** | `ipsw kernel version kernelcache.release.iPhone19,4` |

### 3.2 双显示屏、分辨率、特殊区域（挖孔/UDC/折痕）与触控实证

通过联合解码 `/device-tree/product/display0`、`/device-tree/product/display1`、`/device-tree/arm-io/disp0`、`/device-tree/arm-io/dispsec` 与 `side-button-location` 物理尺寸结构（已用 D27AP `64.584 × 139.766 mm @460 PPI = 1170 × 2532 px` 反向验算确认单位为 $10^{-4}\text{ mm}$），得出 V68AP 双屏的 **100% 精确几何参数**：

| 参数项 | 外屏（Cover Display：`display0` / `disp0`） | 内折屏（Inner Foldable：`display1` / `dispsec`） | 交叉验算依据 |
|---|---|---|---|
| **DeviceTree 显示管线节点** | `/device-tree/arm-io/disp0` (`disp0,t8160`, `phandle=233`) | `/device-tree/arm-io/dispsec` (`dispsec,t8160`, `phandle=258`) | `disp0` `primary=0`, `surface-type=1`；`dispsec` `primary=1`, `surface-type=2` |
| **对应 DCP 协处理器** | `arm-io/dcp` + `dcp0-expert` (`internal-index=0`) | `arm-io/dcpsec` + `dcpsec-expert` (`internal-index=1`) | 另有外接 `dispext0` (`framebuffer-height=2160`) + `dcpext0` + `display-crossbar0` |
| **Exclave 显示管线** | `exdisplaypipe` (`display-index=0`, `TDispTargetP68`) | `exdisplaypipe1` (`display-index=1`, `TDispTargetS68`) | Kext: `com.apple.driver.EXDisplayPipeH19P` |
| **Framebuffer UUID** | `1C896A2B-F0D7-405C-8D0F-66E4B80AD044`（同时写入 `/product` 顶层） | `BF0DC480-5EE2-4EC1-B02B-C75E94759832` | `/device-tree/product/display{0,1}.framebuffer-identifier` |
| **像素密度（PPI）** | **`460.0 PPI`**（`dot-pitch-float = 1139146752 = 0x43E60000`） | **`430.0 PPI`**（`dot-pitch-float = 1138163712 = 0x43D70000`） | IEEE-754 float32 实测解码 |
| **UI 缩放与默认旋转** | `display-scale = 3` (`@3x`), `display-rotation = 0`（竖屏） | `display-scale = 3` (`@3x`), `display-rotation = 270`（展开横屏） | `/device-tree/product/display{0,1}` |
| **有效物理尺寸** | **`77.170 mm × 112.277 mm`**（宽比例护照型外屏） | **`110.802 mm × 157.530 mm`**（展开横屏 `157.530 × 110.802 mm`） | `side-button-location[0..1] / 10000` |
| **精确有效像素分辨率** | **`1398 × 2034 px`**（`466 × 678 pt @3x`） | 竖屏 **`1878 × 2670 px`** / 横屏 **`2670 × 1878 px`**（`626 × 890 pt @3x`）<br>注：`dispsec` 另声明 `canvas-width = 2007`, `canvas-height = 2853` | 三重独立闭环：<br>1) `product.artwork-device-subtype = 2034`；<br>2) 外屏挖孔 `1199 + 111 + 88 = 1398`（右上对称留白 88 px）；<br>3) 内屏折痕 `Fold = [0, 1335, 1878, 0]`（`1335×2 = 2670`，宽 `1878`） |
| **屏幕圆角（Corner Radius）** | `[8.0, 8.0, 59.0, 59.0]`（铰链侧 8 pt 小圆角，外侧 59 pt 大圆角） | `[55.0, 55.0, 55.0, 55.0]`（四角对称 55 pt） | `display-corner-radius` base64 4×float32 解码 |
| **特殊避让区（Special Regions）** | 1 处：`Jindo`（灵动岛/单挖孔）<br>`circular`, frame `[1199, 88, 111, 111]`（右上角） | 2 处：<br>• Region 0：`BlankableRR`（**屏下摄像头 UDC**），`circular`, `[63, 710, 111, 111]`<br>• Region 1：`Fold`（**中轴折痕**），`[0, 1335, 1878, 0]` | `/device-tree/product/display{0,1}.special-region-*` |
| **距离传感器 / 亮度配置** | `has-prox = 1`；`core-brightness/brightness-primary` (`display-id=0`) | `has-prox = 0`；`core-brightness/brightness-secondary` & `brightness-secondary-doe1` | 另新增 `exbright/{contrast-indicator-0, 1}`、`display-health-monitor` |
| **触控与 EEPROM 节点** | `mtp/.../multi-touch` (`V68PS1`, `service-display=233`)、`display-eeprom`、`mogul-display` | `mtp/.../multi-touch2` (`V68SS1`, `service-display=258`)、`display-eeprom-2`、`mogul-display2` | 另新增 `mtp/.../nova`（Camera Control 电容/压感按键） |

> **对 W2-5（灵动岛避让 Tweak）的关键利好**：外屏 `display0` 原生即定义为右上角单圆孔 `Jindo`（`[1199, 88, 111, 111]`），内屏 `display1` 原生定义为 `BlankableRR`（UDC）+ `Fold` 折痕，说明 iOS 27 `SpringBoard` 本身就支持非居中挖孔与双屏几何切换；但移植到小米 18 Fold 时，小米外屏/内屏物理挖孔坐标与 V68AP 不同，仍需 W2-5 的 `aperture.dylib` 动态重定位。

---

## 4. V68AP 新增硬件节点全量盘点与 IOKit 依赖审计

V68AP DeviceTree 共 **552 个节点**（对照 D27AP 为 344 个，公共 237 个，**V68 独有 315 个**，D27 独有 107 个）。以下按功能子系统归并全部 315 个新增节点，对照只读源码 `tools/fwprep/registry.go`、`kernel/iokit.cpp` 与 `kernel/bsd_sysctl.cpp` 给出精确依赖分级（**必需 / 可软模拟 / 可忽略**）与处理方案。

### 4.1 架构原理速览（`iDroid` 如何消费 DeviceTree）

```mermaid
flowchart LR
    DT["DeviceTree.v68ap.im4p"] --> FW["fwprep/registry.go<br/>dtToNodes + fills + added + drop"]
    FW --> REG["registry.bin<br/>(IODeviceTree + IOService 平面)"]
    REG --> IOK["kernel/iokit.cpp<br/>IOServiceGetMatchingServices /<br/>IOConnectCallMethod"]
    IOK --> DISP["IOMobileFramebufferShim<br/>(挂在 disp0 / dispsec 下)"]
    IOK --> HID["IOHIDEventDriver<br/>(touchscreen + buttons)"]
    IOK --> CORE["AppleMobileFileIntegrity /<br/>AppleKeyStore / IOPMrootDomain /<br/>IOSurfaceRoot / RgfxAccelerator"]
```

核心事实（基于 `tools/fwprep/registry.go:L308-321` 与 `kernel/iokit.cpp:L1256-1260`）：
- `iDroid` **仅在 `IOService` 平面发布内核真实实现了 UserClient 的极少数服务**（`IOResources`、`AppleMobileFileIntegrity`、`IOPMrootDomain`、`IOSurfaceRoot`、`AppleSEPManager`、`AppleKeyStore`、`IOKitDiagnostics`、`IOUserServer`、`AppleAPFSContainer`、`IOHIDEventDriver`、`IOMobileFramebufferShim`、`RgfxAccelerator`）；
- DeviceTree 节点本身只存在于 `IODeviceTree` 平面，**只要没有被发布到 `IOService` 平面，绝大多数硬件节点在用户态只被当作静态配置读取或直接跳过**；只有少数被 `launchd` / `MobileGestalt` / `backboardd` / `SpringBoard` 按 `IODeviceTree` 路径探测后触发特定守护进程启动的节点（如 `wlan`、`baseband`、`xART`、`filesystems.e-apfs`、`exclaves-enabled`、`disp0`/`dispsec`）才需要主动裁剪或软模拟！

### 4.2 V68AP 新增节点逐类分级与处理矩阵

| 子系统 | V68AP 新增节点（代表路径） | 依赖分级 | 对 `iDroid` 源码的影响分析（`registry.go` / `iokit.cpp` / `bsd_sysctl.cpp`） | 建议处理方案（W2-1 补齐 / W2-6 / M3） |
|---|---|---|---|---|
| **1. 双显示管线 & 显示配置** | `arm-io/dispsec`、`product/display0`、`product/display1`、`dcpsec`、`dcp0-expert`、`dcpsec-expert`、`dcp-sac-controller`、`dcpsec-sac-controller`、`dispext0`、`dcpext0`、`display-crossbar0`、`display-health-monitor`、`i2c3/display-eeprom-2*`、`mogul-display*` | **必需（MVP 单屏）**<br>**可软模拟（M3 双屏）** | • `registry.go:L439-446` 按 `activeProfile.Display.Services` 往 `disp0`（或 `dispsec`）下挂载 `IOMobileFramebufferShim`；<br>• `iokit.cpp:L64, L1789-1844` 目前只有全局单一 `kPanelWidth/kPanelHeight/kPanelPpi` 和单份 `g_front`，未区分不同 `IOMobileFramebufferShim` 连接；<br>• `chosen.display-scale` 已在 `registry.go:L217` 注入 `3`（与 V68AP 双屏均为 `@3x` 一致）。 | **分阶段落地**：<br>1) **MVP 启动验证**：仅在 `disp0`（或通过 profile 选定主屏）挂一个 `IOMobileFramebufferShim`，分辨率先用 `1398×2034 @460ppi`（外屏）验证桌面点亮；<br>2) **M3 折叠热切换**：在 `iokit.cpp` 按连接所属节点（`disp0` vs `dispsec`）分别返回 `GetDisplaySize`/`GetDotPitch`/`GetDisplayArea`，并将折叠事件联动 `hostlink` 分辨率切换与 `gpu-host --mode`。 |
| **2. 折叠 / 铰链传感器体系** | `defaults.hinge-hw-partition-size=1`、`aop/iop-aop-nub/{accel_1, gyro_1, hgaccel_1, als2a, als2b}`（含 `angle-dependent=1`）、`compass.compass-sens-angle-table`、`compass-sens-calibration-closed`、`aop-smart-cover`（公共节点）<br>*内核实证字符串*：`HingeAngle`、`EnableHingeAngleOverride`、`HingeAngleOverrideValue`、`iomfb_RuntimeProperty_enableHingeAngleOverride`、`AppleClamshellState` | **可软模拟** | • V68AP 没有单独名为 `hinge` 的物理芯片节点，而是通过 **AOP 双 IMU（`accel`/`accel_1` + `gyro`/`gyro_1`）+ 双磁力计角度标定表 + `aop-smart-cover`** 在 AOP 固件内融合计算铰链角度，再经 HID / IOMFB 属性（`HingeAngle` / `AppleClamshellState`）上报给 `backboardd`/`SpringBoard`；<br>• `iokit.cpp` 当前未发布 AOP HID 传感器服务，因此开机不会因缺少真实传感器驱动而阻塞，但需要软模拟角度/开合态以触发 iOS 原生内外屏切换。 | • **MVP 启动**：保留 DT 节点即可，无阻塞；<br>• **W2-6 / M3**：在 `iokit.cpp` 为 `IOMobileFramebufferShim` 与 `IOPMrootDomain` 增加 `HingeAngle` / `AppleClamshellState`（以及可选 HID Hinge Angle `UsagePage=0x20, Usage=0x8A` 或 Apple 私有 page `0xFF00`）软模拟接口，由 Android 侧 `WindowLayoutInfo` / 铰链传感器通过 `hostlink` 下发角度（`0°` 折叠 / `180°` 展开）。 |
| **3. 屏下摄像头（UDC）与相机控制键** | `product/display1.special-region-0-type='BlankableRR'`、`product/camera.inner-camera=1`、`inner-max-video-fps-1080p=30`、`product.supports-camera-button=1`、`arm-io/mtp/iop-mtp-nub/nova`、`arm-io/isp-exclave-proxy`、`arm-io/isp-exclave-s-proxy` | **可忽略** | • `iDroid` 不模拟相机采集（`Gpu.java:L126` 已明确 `--gpu-not cameracaptured`）；<br>• `BlankableRR` 仅影响内屏相机的打孔遮罩区域绘制，不阻塞 SpringBoard；<br>• `nova` 仅存在于 `IODeviceTree` 平面，不发布 `IOService`。 | 无需驱动实现；保持 `cameracaptured` 禁 GPU / 不暴露相机 `IOService` 即可。 |
| **4. 侧键 Touch ID（Mesa）与按键** | `arm-io/spi1/mesa`（`compatible='biosensor,mesa'`, `mesaType=2`, `sensor-id=13144`）、`buttons`（仅 `volup`/`voldown`/`hold`，无 `ringerab`）；无 `pearl-camera`（无 Face ID） | **可忽略（启动）**<br>**可选软模拟（解锁）** | • `AppleMesaSEPDriver` 仅在真实内核运行；`iDroid` 不发布 `AppleBiometricSensor` / `AppleMesaSEPDriver` 服务；<br>• `iokit.cpp:L1845-1849` 已在 `AppleKeyStore` selector 7 返回 `0x6`（无密码 + 已首次解锁），直接跳过锁屏与生物认证阻塞；<br>• `registry.go:L396` 已发布通用 HID `buttons`（Consumer Page `0x0C/0x01`），与 V68AP 三键布局完全兼容。 | 无需实现 Mesa 驱动；注意验证 `biometrickitd` 在存在 `IODeviceTree:/arm-io/spi1/mesa` 但无 `IOService` 时是否会高频重试刷日志，若刷日志可在 `registry.go` `drop(tree, "mesa")` 静音。 |
| **5. Exclave 安全隔离与代理体系** | `product.exclaves-enabled=1`、`product.has-exclaves=1`、`arm-io/esm` (`iop,exclave-sep-manager`)、`exdisplaypipe`/`exdisplaypipe1`、`dcp-exclave-mailbox`、`dcpsec-exclave-mailbox`、`isp-exclave-proxy`、`ane-exclave-proxy`、`ane1-exclave-proxy`、`aop-exclave-mailbox`、`aop2-exclave-mailbox`、`audio-*-proxy`、`exclaves-test`、`defaults.exclave-io-ranges` | **必需（需裁剪/置零标志）** | • **高优先级发现**：`bsd_sysctl.cpp:L90-91` 已正确向用户态宣告 `kern.exclaves_status = 0xFF (EXCLAVES_STATUS_NOT_SUPPORTED)` 与 `kern.exclaves_relaxed_requirements = 1`；<br>• 但 D27AP DeviceTree 中 `exclaves-enabled = 0` / `has-exclaves = 0`，而 V68AP 中**二者均为 `1`**！若用户态（如 `BacklightServices`、`CoreBrightness`、`exbright`、`audio`、`mediaserverd`）读 `IODeviceTree:/product` 看到 `has-exclaves=1` 后尝试打开 Exclave 服务或等待 `esm`，可能引发超时或反复重启。 | 在 `registry.go` 中针对 `v68ap`（或统一在 `added["product"]` 中）：<br>1) 将 `product` 节点的 `exclaves-enabled` 与 `has-exclaves` 覆写为 `u32(0)`；<br>2) 保持 `bsd_sysctl.cpp` 的 `kern.exclaves_status = 0xFF`、`kern.exclaves_relaxed_requirements = 1`；<br>3) 若启动日志出现 `exbright` / `exclaves-test` 报错，直接 `drop(tree, "exbright")`、`drop(tree, "exclaves-test")`。 |
| **6. 亮度 / 背光扩展** | `core-brightness/{brightness-primary, brightness-secondary, brightness-secondary-doe1}`、`exbright/{contrast-indicator-0, contrast-indicator-1}` | **可忽略** | 属 `IODeviceTree` 静态参数表，供 `CoreBrightness` 读取曲线；缺失背光硬件 UserClient 时 `backboardd` 会退化为常量亮度。 | 默认保留；仅当 `exbright` 强依赖 Exclave 报错时在 `registry.go` 剔除 `exbright`。 |
| **7. SEP / ANE / 双 GPU ASC / 音频 DMA** | `sep/iop-sep-nub/{Sandcat, InvalidateHmac}`（`xART` 仍存在并已被 `removed` 剔除）、`ane0`/`ane1`（双 ANE + `dart-ane0/1`）、`gfx1-asc`（AGXG19P）、`aop2`、`admac-*`、`iop-audio-controller/*`、`i2c2/audio-codec (cs42l79)`、`error-handler/*`、`ced-ssw`、`soc-misc`、`soc-reporter`、`dart-tlbi-aperture` | **可忽略** | • `xART` 仍位于 `sep/iop-sep-nub/xART`，现有 `registry.go:L236` (`removed["xART"] = true`) **自动生效**；<br>• `AppleSEPManager` 与 `AppleKeyStore` 已在 `registry.go:L317-318` 与 `iokit.cpp:L1845-1874` 提供最小软实现；<br>• ANE / Audio DMA / ErrorHandler / DART 均不发布 `IOService`，CoreML 会自动回落 CPU/Metal，音频继续走 `iDroid` 自带的 `AudioLink`。 | 无需额外处理；保持现有 `xART` 删除与 `AppleKeyStore` 软模拟即可。 |
| **8. 无线 / 基带 / USB-C / 杂项** | `centauri`、`apcie/pci-bridge0/centauri-{alpha,beta,control}`、`baseband-pcie-leda`、`baseband-ptd`、`aop-spmi0/{uwb0,wlan-heb}`、`aop-spmi1/{uwb,wlan-idc}`、`fillmore`（BT）、`port-usb-c-1`、`sacm-jasper`、`machine-timeouts` | **必需（需检查裁剪）** | • `registry.go:L432, L436` 已 `drop(tree, "wlan")` 和 `drop(tree, "baseband")`；<br>• V68AP 新增了自研通信模块节点 `centauri`（`baseband-chipset='int2'`, `wifi-chipset='proxima'`）以及 `baseband-pcie-leda`、`wlan-idc`、`wlan-heb`；若 `launchd` / `CommCenter` / `wifid` 探测 `centauri` 或 `wlan-idc`，可能重现"等待永不启动的基带/Wi-Fi 守护进程"卡死。 | 建议在 `registry.go` 保持 `drop(tree, "wlan")`、`drop(tree, "baseband")` 的同时，为 `v68ap` 额外增加 `drop(tree, "centauri")`、`drop(tree, "baseband-pcie-leda")`、`drop(tree, "wlan-idc")`、`drop(tree, "wlan-heb")`（无副作用，可防 `CommCenter`/`wifid` 误触发）。 |
| **9. 文件系统与 `chosen` / `bsd_sysctl` 同步项** | `filesystems.e-apfs = 1`（与 D27AP 一致）、`chosen.chip-id` / `chosen.board-id`、`bsd_sysctl.cpp` 硬编码 | **必需** | • `registry.go:L413-415` 删除 `filesystems.e-apfs` 对 V68AP **直接有效**；<br>• **发现 `bsd_sysctl.cpp` 仍有 3 处未参数化硬编码**（只读审计当前 `fold/dev`）：<br>  1) `L57`: `kern.version` 硬编码为 `24B156` / `T8110` 串；<br>  2) `L96`: `hw.jetsam_properties_product_type` 硬编码为 `"D27"`（V68AP 应为 `"V68"`）；<br>  3) `L125`: `hw.targettype` 硬编码为 `"D27"`（V68AP 应为 `"V68"`）。<br>• `registry.go:L450-452` 与 `L196-200` 中序列号/UUID 仍含 `D27` 字样（非阻塞，但建议随 profile 参数化）。 | 通知「代码实现」在 W2-1 后续迭代中将 `kern.version`、`hw.targettype`、`hw.jetsam_properties_product_type` 接入 `device_profile.generated.h`（直接消费下节实证字段）。 |

---

## 5. `profiles/v68ap-19,4.json` 100% 实证字段补全表

可直接回填至 `D:\iPhone-18-Fold\iDroid\profiles\v68ap-19,4.json`（除 `firmware.patchSets` 待 W2-2 解包 `dyld_shared_cache_arm64e_x1` 补齐外，其余字段均已 100% 实证）：

```json
{
  "schemaVersion": 1,
  "id": "v68ap-19,4",
  "identity": {
    "product": "iPhone19,4",
    "deviceName": "iPhone Duo",
    "board": "V68AP",
    "model": "V68AP",
    "targetType": "V68",
    "compatible": ["V68AP", "iPhone19,4", "AppleARM"]
  },
  "firmware": {
    "productVersion": "27.2.1",
    "build": "24B91034",
    "ipswUrl": "https://updates.cdn-apple.com/2026FallFCS/a553d457-a2b6-4b9d-86f9-2f9d67631fd6/iPhone19,4_27.2.1_24B91034_Restore.ipsw",
    "ipswFileName": "iPhone19,4_27.2.1_24B91034_Restore.ipsw",
    "archiveSizeBytes": 13445557143,
    "members": {
      "system": { "path": "141-28898-100.dmg.aea", "sizeBytes": 9529458688 },
      "cryptex": { "path": "141-28400-104.dmg.aea", "sizeBytes": 2415919104 },
      "deviceTree": { "path": "Firmware/all_flash/DeviceTree.v68ap.im4p", "sizeBytes": 74466 },
      "kernelCache": { "path": "kernelcache.release.v6x-pandia", "sizeBytes": 23995868 }
    },
    "dyldCache": {
      "prefix": "dyld_shared_cache_arm64e_x1",
      "baseName": "dyld_shared_cache_arm64e_x1",
      "relativePath": "/System/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e_x1"
    },
    "patchSets": []
  },
  "soc": {
    "chipId": "0x8160",
    "boardId": "0x0E",
    "cpuType": "T8160",
    "socGeneration": "H19",
    "cores": { "total": 6, "efficiency": 4, "performance": 2 },
    "memoryClassGiB": 12,
    "appArch": "arm64e.x1",
    "graphicsFeatureSet": "APPLE11"
  },
  "os": {
    "kernelRelease": "27.2.0",
    "kernelBuild": "xnu-13432.52.2~7",
    "kernelDate": "Tue Oct 13 23:50:12 PDT 2026",
    "releaseArch": "RELEASE_ARM64_T8160",
    "kernelVersionString": "Darwin Kernel Version 27.2.0: Tue Oct 13 23:50:12 PDT 2026; root:xnu-13432.52.2~7/RELEASE_ARM64_T8160",
    "osVersion": "24B91034"
  },
  "display": {
    "panels": [
      {
        "id": "cover",
        "deviceTreeNode": "disp0",
        "productDisplayNode": "display0",
        "framebufferUuid": "1C896A2B-F0D7-405C-8D0F-66E4B80AD044",
        "widthPx": 1398,
        "heightPx": 2034,
        "ppi": 460,
        "scale": 3,
        "rotationDeg": 0,
        "touchInsetMm": 2,
        "specialRegions": [
          { "type": "Jindo", "curve": "circular", "frame": [1199, 88, 111, 111] }
        ]
      },
      {
        "id": "inner",
        "deviceTreeNode": "dispsec",
        "productDisplayNode": "display1",
        "framebufferUuid": "BF0DC480-5EE2-4EC1-B02B-C75E94759832",
        "widthPx": 1878,
        "heightPx": 2670,
        "canvasWidthPx": 2007,
        "canvasHeightPx": 2853,
        "ppi": 430,
        "scale": 3,
        "rotationDeg": 270,
        "touchInsetMm": 2,
        "specialRegions": [
          { "type": "BlankableRR", "curve": "circular", "frame": [63, 710, 111, 111] },
          { "type": "Fold", "frame": [0, 1335, 1878, 0] }
        ]
      }
    ],
    "primaryPanel": "cover",
    "initialMode": { "widthPx": 1398, "heightPx": 2034 },
    "services": [
      { "deviceTreeNode": "disp0", "class": "IOMobileFramebufferShim" }
    ]
  },
  "registryOverrides": {
    "productZeroProps": ["exclaves-enabled", "has-exclaves"],
    "extraDropNodes": ["centauri", "baseband-pcie-leda", "wlan-idc", "wlan-heb"]
  },
  "fieldStatus": {
    "identity": "verified-from-DeviceTree.v68ap.im4p",
    "soc": "verified-from-DeviceTree-and-BuildManifest",
    "os": "verified-from-kernelcache.release.v6x-pandia",
    "display": "verified-from-DeviceTree-product-display0-display1-and-disp0-dispsec",
    "firmware.patchSets": "pending-W2-2-DSC-extraction; fail-closed"
  }
}
```

---

## 6. G3 决策门（V68AP 硬件依赖门）判定汇总

| G3 核查项 | 当前状态 | 实证结论 | 待补齐环节 |
|---|---|---|---|
| 1. `chip-id` / `board-id` / `compatible` / XNU 版本串 | **已闭环** | `0x8160` / `0x0E` / `V68AP` / `xnu-13432.52.2~7/RELEASE_ARM64_T8160` 全部实证 | 无（可直接回填 `profiles/v68ap-19,4.json`） |
| 2. 显示与触控拓扑（单屏 MVP / 双屏 M3） | **已闭环（设计明确）** | `disp0` (`1398×2034 @460ppi`) 与 `dispsec` (`1878×2670 @430ppi`) 几何闭环；现有 `IOMobileFramebufferShim` + HID `touchscreen` 可零阻塞支撑单屏 MVP，M3 扩展双连接 + `HingeAngle` | W2-6 / M3 实现双屏与铰链软模拟 |
| 3. 生物识别 / 基带 / Wi-Fi / Exclave 启动阻塞风险 | **低风险（可控）** | 无 Face ID 依赖；`xART`/`e-apfs`/`wlan`/`baseband` 现有清理逻辑直接适用；需补 `exclaves-enabled=0`、`has-exclaves=0` 与 `centauri` 节点清理 | W2-1 补丁 `registry.go` + 首次 V68AP 启动日志复核 |
| 4. QuartzCore DSC 补丁偏移与 Slide Info 版本 | **待 W2-2 补齐** | `AccelServer::renderer()` 与 `CAMetalContextCreate()` 在 `24B91034` `dyld_shared_cache_arm64e_x1` 中的地址与 Slide Info 版本尚未提取 | **W2-2** 解出 OS Cryptex DSC 后一次性补全并闭环 G3 |

**最终判定建议**：**G3 有条件通过（CONDITIONAL PASS）**。V68AP 的硬件依赖栈已完全透明，不存在会推翻轨 B 架构的不可解硬阻塞；建议总控立即放行 **W2-2（`arm64e_x1` 指令普查 + QuartzCore 偏移定位）** 与 **W2-6（折叠壳层与 `hostlink` 协议设计）**。若后续真机实测发现 `BacklightServices` 或 `SpringBoard` 对双屏/Exclave 存在意外隐式死等，仍可无缝按主规划启用兜底 C3（`iPhone19,2` `24B156` 单因素对照）或 C2（`iPhone14,7` + 折叠壳层 + Tweak）。