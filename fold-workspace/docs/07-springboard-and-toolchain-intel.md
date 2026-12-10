# W1-5：iOS 27 SpringBoard 灵动岛逆向情报 + 无 macOS 构建 `arm64e` dylib 路线调研

> 撰写人：网络搜索 | 查证日期：2026-12-10 | 对应任务：W1-5（Wave 2 Tweak 与工具链输入）  
> 适用范围：轨 A（`iPhone14,7` / iOS 27.2.1 `24B156`）与轨 B（`iPhone19,4` / iOS 27.2.1 `24B91034`）的 `SpringBoard` 灵动岛位置/尺寸/显隐定制 Tweak，以及在 Windows 无本地 macOS 条件下编译与 ad-hoc 签名 `arm64e` `.dylib` 的工程路线。

---

## 1. 一句话结论

1. **SpringBoard 灵动岛架构稳定延续至 iOS 27**：核心控制链路为 `SBSystemApertureController` → `SBSystemApertureViewController` → `SBSADefaultContainerLayoutProvider` / `SBSAContainerViewDescription` → `SBSystemApertureContainerView`（**注意：不存在 `SBSAContainerViewController` 类，已实证纠偏**）；且 iOS 27 新增了 `-[SBSystemApertureSettings landscapeUsesPortraitElementPositioning]` 等多形态定位接口，适合通过纯运行时探测（`objc_getClass` + `method_exchangeImplementations`）做版本无关 Hook。
2. **Windows 无本地 macOS 构建 `arm64e` dylib 推荐组合**：
   - **主路线（零 ABI/许可风险）**：**GitHub Actions 官方 macOS Runner（`xcode-27` / `macos-26`）**，直接复用 `tiann/iDroid` 上游 CI 同款 `xcrun -sdk iphoneos clang -arch arm64e` + `codesign -f -s -`。
   - **本地备选（离线秒级迭代）**：**WSL2 + LLVM `clang --target=arm64e-apple-ios` + `ld64.lld` + 纯 C / ObjC Runtime（`objc_msgSend`）+ 最小 `.tbd` 桩 + `ProcursusTeam/ldid`**，完全规避私有 Apple SDK 拷贝与许可灰区，且同一份源码可无缝在主路线编译发布。

---

## 2. iOS 18 / 26 / 27 `SpringBoard` 灵动岛公开逆向情报

### 2.1 类名纠偏与核心类层级（**已证实**）

通过核查公开的 iOS 18.2（`EthanArbuckle/iPhone17-1_18.2_22C152_Restore`、`qingralf/iOS18-Runtime-Headers`）、iOS 26.0/26.1（`samhenrigold/SpringBoard_Disassembly-26.0_23A343` 共 194 个 `SBSystemAperture`/`SBSA` 头文件、`EthanArbuckle/iPhone18-3_26.1_23B85_Restore`）以及 iOS 27.0 符号差异报告（`ipsw-diffs/ios-27` 与 `blacktop/ipsw-diffs`），确认核心架构如下：

> **重要纠偏（已证实）**：在 iOS 17 / 18 / 26 / 27 的 `SpringBoard.framework` 公开头文件与符号 diff 中均**未找到** `SBSAContainerViewController` 类；实际负责容器视图与布局描述的是 `SBSystemApertureViewController` + `SBSystemApertureContainerView` + `SBSAContainerViewDescription` + `SBSADefaultContainerLayoutProvider`。W2-5 编写 Tweak 时应以此处核实的真实类名为准。

| 类名 | 所属框架 | 核心职责 | 核实关键方法 / 属性（均来自真实头文件或符号 diff） | 版本核实状态 |
|---|---|---|---|---|
| **`SBSystemApertureDefaults`** | `SpringBoardFoundation.framework` | 灵动岛全局 `NSUserDefaults` 开关域（继承 `BSAbstractDefaultDomain`） | 绑定键：<br>- `SBSuppressDynamicIslandCompletely`（`suppressDynamicIslandCompletely`，**全局彻底隐藏灵动岛**）<br>- `SBAlwaysShowSystemApertureOnClonedDisplays`<br>- `SBAlwaysShowSystemApertureInSnapshots`<br>- `SBAlwaysRenderSystemApertureFillOnGPU`<br>- `SBNeverRenderSystemApertureFillOnGPU`<br>- `SBEnableSystemApertureStateCollection` | **已证实**（iOS 17 / 18.2 / 26.1 源码一致；iOS 27 **推测延续，待 W2-2 查 DSC 符号确认**） |
| **`SBSystemApertureController`** | `SpringBoard.framework` | 顶层总控：管理窗口、生命周期、全局抑制/限制断言 | - `suppressSystemApertureCompletelyWithReason:`<br>- `restrictSystemApertureToDefaultLayoutWithReason:`<br>- `restrictSystemApertureToInertWithReason:`<br>- `overrideContainerRenderingStyleAssertion:` | **已证实**（iOS 17 / 26.0 头文件） |
| **`SBSystemApertureWindow`** | `SpringBoard.framework` | 继承自 `UIWindow`，悬浮于状态栏之上的灵动岛独立窗口 | 顶层窗口坐标系与触摸穿透入口（`pointInside:withEvent:`） | **已证实**（iOS 17 / 26.0 头文件） |
| **`SBSystemApertureViewController`** | `SpringBoard.framework` | 核心 VC：驱动 `SBSA` Preferences 响应链、更新容器与元素几何、管理窗口父中心 | - `minimumSensorRegionFrame`（传感器/挖孔最小区域）<br>- `containerParentCenter` / `setContainerParentCenter:`（**容器父级中心坐标**）<br>- `_handleContainerParentUpdatesFromPreferences:context:`<br>- `_handleContainerAndElementUpdatesFromPreferences:orderedElementViewControllers:context:`<br>- `portalFrameReferenceCoordinateSpace`（**iOS 27 新增**，替代旧版 `indicatorSourceViewFrameReferenceCoordinateSpace`）<br>- `parentViewForElevatedSubBackgroundForSystemApertureContainerView:`（**iOS 27 新增**） | **已证实**（iOS 26.0 头文件 + **iOS 27.0 符号 diff 实证**） |
| **`SBSystemApertureContainerView`** | `SpringBoard.framework` | 灵动岛黑色药丸实体 `UIView`，承载背景模糊、阴影、点击热区与内容视图 | - `setFrame:` / `setCenter:` / `setBounds:` / `layoutSubviews`<br>- `containerViewDescription`<br>- `_layoutHitTestViewWithBounds:`<br>- `elevationStyle` / `setElevationStyle:` / `_updateElevatedGainMapRenderingConfiguration`（**iOS 27 新增**）<br>- `backgroundGroupingView` / `subBackgroundGroupingView` / `elevatedSubBackgroundGroupingView`（**iOS 27 新增**） | **已证实**（iOS 26.0 头文件 + **iOS 27.0 符号 diff 实证**） |
| **`SBSAContainerViewDescription`** & **`...Mutator`** | `SpringBoard.framework` | 不可变/可变布局描述对象，记录每个容器在每一帧的几何目标值 | - `contentBounds` / `_setContentBounds:`<br>- `contentCenter` / `_setContentCenter:`<br>- `contentScale` / `_setContentScale:`<br>- `elevationStyle` / `_setElevationStyle:`（**iOS 27 新增**） | **已证实**（iOS 26.0 头文件 + **iOS 27.0 符号 diff 实证**） |
| **`SBSADefaultContainerLayoutProvider`** | `SpringBoard.framework` | Preferences 栈中的默认容器几何计算器 | - `preferencesFromContext:`<br>- `_updatedContainerViewDescription:transitionDescriptions:context:` | **已证实**（iOS 26.0 头文件） |
| **`SBSAPlatformMetricsContext`** | `SpringBoard.framework` | 提供设备传感器区域（`sensorRegion`）、屏幕边距、圆角等平台几何指标 | 由 `SBSA` 上下文注入给所有 LayoutProvider（**推测**是控制灵动岛对齐内/外屏不同挖孔位置的最干净上游入口，具体 selector 需 W2-2 从 `24B156`/`24B91034` DSC dump 核实） | **已证实类名**（iOS 26.0 头文件）；方法细节 **待 W2-2 验证** |
| **`SBSystemApertureSettings`** | `SpringBoard.framework` | 原型调试参数（`PTSettings` 子类） | - `landscapeUsesPortraitElementPositioning` / `setLandscapeUsesPortraitElementPositioning:`（**iOS 27 新增！**） | **已证实**（iOS 26.0 头文件 + **iOS 27.0 符号 diff 实证**） |
| **`SBSystemApertureLayoutMonitorServer`** | `SpringBoard.framework` | 跨进程广播灵动岛边界给状态栏与前台 App（决定安全区/状态栏避让） | 关联系统状态栏避让与 App 顶部安全区读取 | **已证实类名**（iOS 26.0 头文件）；内部方法 **待 W2-2 验证** |

### 2.2 iOS 18 → iOS 26 → iOS 27 架构演变对比

| 维度 | iOS 18（已证实） | iOS 26（已证实） | iOS 27（基于 `24A5355q` vs `24A5370h` 符号 diff 实证） |
|---|---|---|---|
| **核心 Preferences 栈架构** | `SBSystemApertureViewController` + `SBSA*PreferencesProvider` | 保持一致（388 个 `SBSystemAperture`/`SBSA` 实现文件） | **保持一致**（`_handleContainerAndElementUpdatesFromPreferences:orderedElementViewControllers:context:` 仍在） |
| **容器渲染层次** | `background` + `subBackground` | 保持一致 | 新增 **Elevated GainMap / HighLevel** 分层（`elevationStyle`、`_elevatedGainMapView`、`SBSystemApertureCurtainViewController.highLevelBackgroundParent`） |
| **坐标参考系** | `indicatorSourceViewFrameReferenceCoordinateSpace` | 同左 | 更名为 `portalFrameReferenceCoordinateSpace`；新增 `_SBSAPinViewToOtherView` |
| **多形态/横屏定位** | 未见此开关 | 未见此开关 | 新增 `SBSystemApertureSettings.landscapeUsesPortraitElementPositioning`（**推测**与折叠屏大内屏/横屏灵动岛定位直接相关） |
| **UserDefaults 彻底隐藏开关** | `SBSuppressDynamicIslandCompletely` | `SBSuppressDynamicIslandCompletely`（已核实源码） | **推测保留**（待 W2-2 抽检 `SpringBoardFoundation` 字符串确认） |

### 2.3 面向小米 18 Fold 的 SpringBoard Tweak 适配建议（供 W2-5）

小米 18 Fold 的挖孔分布为：**外屏居中单孔** + **内屏右上角单孔**，而 iPhone Duo 为外屏角落单孔 + 内屏屏下 UDC。建议 W2-5 Tweak 采用「三层渐进 Hook + 环境变量/配置文件热切」策略：

1. **零代码测试层（最小可用验证）**：直接读写 `com.apple.springboard` 域的 `SBSuppressDynamicIslandCompletely`（验证内屏彻底隐藏是否生效）及 `SBSystemApertureDefaults` Hook。
2. **视图几何移位层（主方案，兼容轨 A `14,7` 与轨 B `19,4`）**：
   - 运行时通过 `objc_getClass("SBSystemApertureContainerView")` 与 `objc_getClass("SBSystemApertureViewController")` 探测类是否存在（找不到则仅打日志安全退出，绝不崩溃）。
   - Hook `-[SBSystemApertureContainerView setCenter:]` / `-[SBSystemApertureContainerView setFrame:]`（或上游 `-[SBSystemApertureViewController setContainerParentCenter:]`），根据当前折叠态（外屏居中 vs 内屏右上角，从共享配置/hostlink 同步文件读取 `dx, dy, scale, hidden`）对坐标做平移与缩放，或设置 `hidden = YES` / `alpha = 0`。
   - **iOS 27 特别注意**：由于 iOS 27 新增了 `highLevelBackgroundParent` / `elevatedSubBackgroundGroupingView` 独立层，单纯改 `SBSystemApertureContainerView.frame` 可能会与独立背景层错位，因此优先 Hook 更上游的 `-[SBSystemApertureViewController setContainerParentCenter:]` 或 `SBSAContainerViewDescription`（W2-5 先同时记录调用日志，M2 真机首轮实测择优）。
3. **注入基础设施核对（结合基线 3.3）**：
   - `tiann/iDroid` 已具备 `AMFI syscall 90 -> 0x3FF`、`fcntl(F_ADDSIGS/F_CHECK_LV)` 全放行、以及 `ikernel.args` 支持 `--only SpringBoard --guest-env DYLD_INSERT_LIBRARIES=/path/to/aperture.dylib`。
   - 唯一需在 W2-5 静态复核的点：`kernel/codesign.cpp:L169` 的 `CS_RESTRICT (0x800) | CS_REQUIRE_LV (0x2000)`，若 `dyld-1378` 因 `CS_RESTRICT` 拒绝加载非平台签名的第三方 `.dylib`，只需在 `codesign.cpp` 中 1 行清除 `CS_RESTRICT` 或给 Tweak 附带 ad-hoc 签名并标记 `CS_PLATFORM_BINARY`。

---

## 3. Windows 无本地 macOS 条件下构建 `arm64e` iOS `.dylib` 路线对比

### 3.1 技术前提（**已证实**）
- 检查 `D:\iPhone-18-Fold\iDroid\scripts\build-audio.sh` 与 `scripts\build-installer.sh`：上游官方构建 guest 二进制的命令为：
  ```sh
  xcrun -sdk iphoneos clang -arch arm64e -miphoneos-version-min=27.0 -O1 -g -Wall ...
  codesign -f -s - [--entitlements ...] <output>
  ```
- `tiann/iDroid` `kernel/codesign.cpp` 不校验证书链，仅要求存在 Mach-O `LC_CODE_SIGNATURE`（ad-hoc 签名即可通过 `dyld` 检查，无需 Apple 开发者证书或 TrollStore）。
- **关键 ABI 约束**：iOS 14+ 到 iOS 27 均采用现代 `arm64e` ABI（`CPU_SUBTYPE_ARM64E` 高位带指针认证 ABI 版本位 `0x80`，Mach-O 使用 `LC_BUILD_VERSION` + `LC_DYLD_CHAINED_FIXUPS`）。非苹果工具链若编出旧 ABI `0x00` 或缺少 `LC_CODE_SIGNATURE`，`dyld-1378` 将直接拒绝加载。
- 顺带核实：`iDroid` 客体运行在关闭 PAC 密钥的模式下，且 `do_mmap` 会对第三方 `.dylib` 自动执行 `rewrite_tpidrro`（见基线 3.3）。

### 3.2 四种可行路线横向对比

| 评估维度 | 路线 1：GitHub Actions 官方 macOS Runner（`xcode-27` / `macos-26`） | 路线 2：WSL2 + LLVM `clang` / `ld64.lld` + 纯 C ObjC Runtime 最小桩 + `ldid` | 路线 3：WSL2 + Theos + Linux 交叉 Clang/`cctools-port` + `theos/sdks` | 路线 4：`zig cc`（跨平台单文件） / `xtool`（SwiftPM） |
|---|---|---|---|---|
| **本地需要 macOS 硬件** | 否 | 否 | 否 | 否 |
| **`arm64e` + PAC 新 ABI (`0x80`) 支持度** | **100% 原生完整**（Apple Clang + Xcode 27.2 SDK + 原生 `ld` + `codesign`） | **中高（需首轮校验）**：LLVM 19–21 支持 `-target arm64e-apple-ios` 及 `-fptrauth-*`，`ld64.lld` 支持 Mach-O chained fixups，但 `arm64e` ABI 版本位与 PAC 细节须用 `llvm-objdump` / 真机 `dyld-1378` 验证 | **中等**：需配现代 Linux `cctools-port` + 支持 `arm64e` 新 ABI 的定制 Clang；社区旧预编译包常缺 `arm64e` 或默认旧 ABI | **`zig cc`：不足**（Zig 内置 Mach-O 链接器主要面向 `arm64`，`arm64e` PAC ABI 不完善）；**`xtool`**：支持较新但偏向完整 SwiftPM App 工程 |
| **ad-hoc 签名方案** | 原生 `codesign -f -s -`（含 `--entitlements`） | `ProcursusTeam/ldid`（AGPL-3.0，Linux/WSL 可直接编译，支持 `-S` ad-hoc 签名与 entitlements） | Theos 内置调用 `ldid` | 仍需额外搭配 `ldid` |
| **开发与配置成本** | **极低**：写 1 个 30 行 `.github/workflows/tweak.yml`，`git push` 后 1–2 分钟下载 artifact；已证实 `actions/runner-images` 提供 `xcode-27`（macOS 27.0.1 + Xcode 27）与 `macos-26` | **中**：WSL2 装 `clang`/`lld` + 编译 `ldid` + 编写约 100 行纯 C `objc_msgSend`/`class_replaceMethod` 代码与极简 `.tbd`（仿 `iDroid` 自带的 `gpu/bundle/compat/IOGPU.tbd`） | **中高**：需安装 WSL2 + Theos + 交叉工具链 + 下载 SDK；优点是可直接写 Logos `%hook` 语法 | `zig cc` 配置低但链接 `arm64e` 易踩坑；`xtool` 需手动导入 Apple 官方 `Xcode.xip` 提取 Darwin SDK，配置较重 |
| **费用与离线能力** | 公开仓库标准 runner **免费不限时长**；私有仓库 GitHub Free 含 $12/月额度（标准 macOS 费率 $0.062/分钟 ≈ 193 分钟/月，单次 Tweak 构建约 1–2 分钟）。**需联网** | **完全免费、100% 本地离线秒级编译** | **完全免费、本地离线编译** | 完全免费、离线（`xtool` 首次需下载 ~10 GB `Xcode.xip`） |
| **许可与合规风险** | **最低（合规）**：在 GitHub 托管的 Apple 硬件上使用官方 Xcode，完全符合 Apple Xcode SLA | **极低（合规）**：自写纯 C 最小声明 + 仅含符号名的 `.tbd` 桩（与 `tiann/iDroid` 仓库内 `IOGPU.tbd` 做法一致），不分发苹果受版权保护的 SDK 头文件 | **存在灰区**：`theos/sdks`（最新仅到 `iPhoneOS16.5.sdk`，2024-11 停更，`NOASSERTION` 许可）再分发了苹果修补版 SDK 文件；且缺少 iOS 17–27 新符号 | `xtool` 要求用户本人从 Apple Developer 合法下载 `Xcode.xip`（合规前提下可用）；`zig cc` 本身 MIT 无风险，但同样需自行准备 `.tbd` |

### 3.3 最终路线推荐

- **推荐主路线（交付与发布产物）：路线 1 — GitHub Actions 官方 macOS Runner（`runs-on: xcode-27` 或 `macos-26`）**
  - **理由**：与 `tiann/iDroid` 上游 `.github/workflows/apk.yml`（实证使用 `runs-on: xcode-27`、`Xcode_27.2.app`）保持 100% 相同工具链；零 `arm64e` PAC ABI 风险、零 SDK 版权灰区、一次构建同时可产出 `aperture.dylib` 与未来可能需要的 `reims-graphics.bundle`。
  - **待确认前提**：需总控确认是否使用一个 GitHub 仓库（公开或私有 Free 额度内均可）跑该 workflow。
- **推荐备选路线（本地离线快速迭代）：路线 2 — WSL2 + LLVM `clang` / `ld64.lld` + 纯 C ObjC Runtime（无完整 Apple SDK）+ `ProcursusTeam/ldid`**
  - **理由**：Tweak 代码全部采用纯 C + `<objc/runtime.h>` / `<objc/message.h>` 最小自声明（只需 `libobjc.A.tbd`、`libSystem.B.tbd`、`CoreGraphics.tbd` 三个极简符号桩即可链接，**不依赖 ObjC 语法糖与私有框架头文件**）。这样**同一份 `aperture.c` 源码**：
    1. 平时可在本地 WSL2 秒级做语法检查与离线交叉编译 Smoke；
    2. 正式上机产物由 GitHub Actions `xcode-27` 一键编出苹果官方 ABI 100% 兼容的 `arm64e` `aperture.dylib`！

---

## 4. 参考来源汇总（均于 2026-12-10 核实）

1. iOS 27.0 `SpringBoard.framework` 真实符号差异（`SBSystemAperture*` / `SBSAContainerViewDescription` / `landscapeUsesPortraitElementPositioning`）：
   - https://github.com/ipsw-diffs/ios-27/blob/d5096bea56150ba74973d0b1a457fad5c1a2550d/diffs/27_0_24A5355q_vs_27_0_24A5370h/DYLIBS/System/Library/PrivateFrameworks/SpringBoard.framework/SpringBoard.md
   - https://github.com/blacktop/ipsw-diffs/blob/f2051b9dfd7c5dd8f5112e6a86f5e054bf6db99a/iOS/27_0_24A5355q_vs_27_0_24A5370h/DYLIBS/System/Library/PrivateFrameworks/SpringBoard.framework/SpringBoard.md
2. iOS 26.0 `SpringBoard` 完整头文件（`SBSystemApertureViewController.h`、`SBSystemApertureContainerView.h`、`SBSAContainerViewDescription.h`、`SBSADefaultContainerLayoutProvider.h`、`SBSystemApertureSettings.h`、`SBSystemApertureWindow.h`）：
   - https://github.com/samhenrigold/SpringBoard_Disassembly-26.0_23A343
3. iOS 26.1 & iOS 18.2 `SpringBoardFoundation` `SBSystemApertureDefaults` 实现：
   - https://github.com/EthanArbuckle/iPhone18-3_26.1_23B85_Restore/blob/90aa0cfe59d9682b4265e1354c8b19ec3c7823ab/System/Library/PrivateFrameworks/SpringBoardFoundation.framework/SpringBoardFoundation/SBSystemApertureDefaults.mm
   - https://github.com/EthanArbuckle/iPhone17-1_18.2_22C152_Restore/blob/e26ed4563f78871c59d2d96856756a65d62517e5/System/Library/PrivateFrameworks/SpringBoardFoundation.framework/SBSystemApertureDefaults.m
   - https://github.com/qingralf/iOS18-Runtime-Headers/blob/cfdd406d3a0bbac8473571dda5482e155b1cc402/PrivateFrameworks/SpringBoardFoundation.framework/SBSystemApertureDefaults.h
4. GitHub Actions macOS / Xcode 27 Runner 镜像清单与定价规则：
   - https://github.com/actions/runner-images/blob/main/images/macos/xcode-27-arm64-Readme.md
   - 本地 `D:\iPhone-18-Fold\iDroid\.github\workflows\apk.yml`、`scripts\build-audio.sh`、`scripts\build-installer.sh`
5. 跨平台 iOS 工具链仓库核实：
   - `theos/theos`：https://github.com/theos/theos
   - `theos/sdks`：https://github.com/theos/sdks
   - `ProcursusTeam/ldid`：https://github.com/ProcursusTeam/ldid
   - `tpoechtrager/cctools-port`：https://github.com/tpoechtrager/cctools-port
   - `xtool-org/xtool`：https://github.com/xtool-org/xtool
