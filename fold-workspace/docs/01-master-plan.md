# iPhone 18 Fold 主规划 (Phase 0)

> 作者: 规划者 | 日期: 2026-12-10 | 状态: 待总控审核
> 前提: 以 `00-context-baseline.md` 为已核实基线,不重复查证。小米 18 Fold 暂无真机,Wave 1/2 全部离线可闭环。

> **总控拍板与前提变更（2026-12-10）**：
> 1. 批准「双轨并行 + 兜底轨 C」路线与 G0–G4 决策门；所有产出统一落盘 D:\iPhone-18-Fold\。
> 2. **硬件前提更新**：团队已有 **Mac 机器**（风险 R2「无 Mac 编译 iOS dylib」降级为低风险，后续可直接用 Mac 原生 Xcode 编译签名）。
> 3. **执行优先级**：需要 **Mac 真机实测** 与 **小米 18 Fold 真机实测** 的任务统一暂缓，当前全力优先推进本机 Windows 可离线闭环的全部调研、源码改造、单测与构建任务。

---

## 1. 总体技术路线与决策门

### 1.1 结论: 采用「双轨并行 + 兜底轨」

| 轨 | 目标 | 固件 | 说明 |
|---|---|---|---|
| **轨 A (交付主线)** | 构建链、SpringBoard Tweak 注入、Android 折叠壳层、GPU 重建、热切换 | `iPhone14,7` / 24B156 (iDroid 已验证) | 风险最低,真机一就绪即可出成果,所有 UI/折叠工作不依赖 iPhone19,4 |
| **轨 B (攻坚线)** | iPhone19,4 / V68AP / 24B91034 移植 | iOS 27.2.1 | IPSW 拆解、arm64e.x1 指令普查与重写器、V68AP DeviceTree 与双屏/铰链 IOKit 模拟 |
| **兜底轨 C** | 降级方案 | 见 1.3 | 轨 B 在决策门 G2/G3 失败时启用 |

理由: 轨 A 的折叠壳层、hostlink 协议、gpu-host 重建与固件版本基本正交,可复用;轨 B 的最大不确定性 (指令覆盖、密钥、隐藏硬件) 全部可先用离线普查量化,再决定投入。

### 1.2 架构原则

1. **设备画像化 (Device Profile)**: 把基线 3.1 列出的硬编码点抽成 `profiles/<device>.json` (机型、board、chip-id、build、DSC 名、QuartzCore 补丁偏移、面板尺寸、disp 数量、launchd 白名单)。轨 A 用 `d27ap-14,7`,轨 B 新增 `v68ap-19,4`。同一套代码,两个画像。
2. **折叠态协议化**: 宿主到客体新增 hostlink 控制包 (fold_state: 外屏/内屏/半开, hinge_angle, panel_w/h, cutout 参数),与固件版本无关。
3. **Tweak 与固件解耦**: 灵动岛 Tweak 通过运行时 class 探测 (`objc_getClass` + 方法列表),不写死偏移,按版本加适配表。
4. **离线可验证**: 每个交付物必须有无真机验收方式 (单测、静态扫描、mock 探针、编译通过)。

### 1.3 决策门

| 门 | 时点 | 判据 | 通过 | 不通过 |
|---|---|---|---|---|
| **G0 环境门** | Wave 1 结束 | Go/NDK/JDK/git/python 就绪;iDroid 源码拉取并可构建 fwprep 与 ikernel (至少编译不报错) | 进入 Wave 2 | 先修环境,轨 B 暂停 |
| **G1 IPSW 门** | Wave 1 结束 | 能合法获取 24B91034 IPSW 与解包所需密钥/镜像 (或可由 ipsw 工具解出 DSC/DeviceTree) | 轨 B 全开 | 轨 B 降为纯调研,资源转轨 A |
| **G2 指令覆盖门** | Wave 2 中 | isa_census 在 arm64e.x1 DSC/内核中,小米 O3 (Armv9.3-A) 不支持的指令类中,可 1:1 重写的覆盖率 >= 99%,且不可重写长尾 < 50 种唯一编码模式 | 进入重写器工程化 | 启用兜底 C1 (见下) |
| **G3 V68AP 依赖门** | Wave 2 末 | DeviceTree + 内核 IOKit 依赖清单中,无「无法软模拟的必需硬件」(双屏、铰链、UDC、Touch ID 侧键、SEP 相关) | 轨 B 进 M3 | 兜底 C2 |
| **G4 真机门** | 手机就绪 | 探针脚本全绿 (CPU Features、Vulkan、折叠态) | M2 启动 | 按探针结果调整 GPU/指令策略 |

### 1.4 兜底轨 C

- **C1 (指令覆盖不全)**: 优先让 arm64e.x1 不可重写长尾指令走**陷入 + 软模拟** (SIGILL handler 解码 + 模拟,参考 PR #46),或仅对热点路径重写、冷路径模拟。
- **C2 (V68AP 硬件依赖不可模拟)**: 回退为「iPhone14,7 24B156 固件 + 折叠屏壳层」,折叠体验由 Android 壳层与 SpringBoard Tweak 在客体侧用 14,7 的 UI 做伪双屏 (外屏/内屏切换时重建画布尺寸 + 改灵动岛位置),交付仍有价值。
- **C3 (iOS 27 其他版本)**: 若 24B91034 密钥/镜像不可得,评估 iPhone19,x 其他机型同代固件或 24B 系列其他 IPSW,只要 arm64e.x1 切片与 DSC 结构一致即可作为轨 B 实验体。

---

## 2. 里程碑 M0 到 M3

| 里程碑 | 目标 | 验收标准 (全部可核验) | 预计 | 是否需真机 |
|---|---|---|---|---|
| **M0 离线就绪** | 环境 + 源码 + 情报 + 探针脚本到位 | 1) `docs/02-env-report.md` 列出各工具链版本与缺口;2) iDroid 仓库在 `iDroid/` 且锁定 commit;3) Windows 下 fwprep (Go) 能编译;4) 硬编码点清单 `docs/03-hardcode-inventory.md` 与基线一致;5) 探针脚本 + 验收清单就位且通过 mock 自测;6) IPSW/密钥可得性结论 (G1) | 2 到 3 天 | 否 |
| **M1 离线构建与普查完成** | 轨 A 全链离线编译通过;轨 B 普查出结论 | 1) Android 折叠壳层 + hostlink + gpu-host 重建代码编译通过 (apk 或 ndk 产物);2) Tweak 脚手架产出 dylib (或 CI 产物);3) 设备画像抽象落地,14,7 画像回归不变;4) `artifacts/isa-census/` 含 19,4 arm64e.x1 报告;5) 通过 G2/G3 或给出兜底决策 | 约 1.5 周 | 否 |
| **M2 真机首轮** | 手机就绪后轨 A 上机 | 1) 探针全绿;2) 14,7 固件在小米 18 Fold 启动到 SpringBoard;3) Tweak 注入成功 (日志可见 DYLD_INSERT 加载);4) 内外屏手动切换后画面尺寸正确且不崩溃 | 手机就绪后 1 周 | 是 |
| **M3 iPhone Duo 固件与体验** | 轨 B 上机 + 体验打磨 | 1) iPhone19,4 24B91034 启动到 SpringBoard (或明确记录阻塞点);2) 灵动岛位置在外屏居中孔、内屏右上孔均正确;3) 铰链事件触发热切换,切换耗时与稳定性达标 (如 10 次连续切换无崩溃) | 2 到 4 周 (取决于 G2/G3) | 是 |

---

## 3. 任务卡

通用约定:
- 共享根目录 `D:/iPhone-18-Fold/`,下简称 `<ROOT>`。
- 估时为单人净工时,阻塞点用于调度提醒。
- 每个任务完成时需在对应文档/脚本头部写明日期、命令、版本,保证可复现。

### 3.1 Wave 1 (零前置依赖,全部可并行)

#### W1-1 | 环境体检与工具链缺口报告
- **负责人**: 代码实现
- **目标**: 摸清本机 Windows (及 WSL/可用的 Mac 或 Linux 构建机) 上 Go、Android SDK/NDK、JDK、CMake/Ninja、Python、git、clang、ipsw CLI、ldid、7z 的版本与可用性,并判断能否本地交叉编译 iOS dylib。
- **输入物**: 本机环境;基线文档第 4 节第 4 条。
- **交付**: `<ROOT>/docs/02-env-report.md`;`<ROOT>/artifacts/env/check-env.ps1` (可重复运行)。
- **验收**: 报告含每个工具的版本/路径/缺失标记;明确给出 iOS dylib 编译方案推荐 (见风险 R2);脚本重复执行结果一致。
- **耗时**: 0.5 天
- **阻塞点**: 无;WSL 未安装时仅标注缺口,不强装。

#### W1-2 | 拉取 iDroid 源码并锁定基线
- **负责人**: 代码实现
- **目标**: clone tiann/iDroid 到 `<ROOT>/iDroid/`,锁定 commit (记录 hash 与 tag v0.2),拉取子模块,跑一次可行的构建 smoke (fwprep `go build`,其余组件尝试编译并记录失败原因)。
- **输入物**: 仓库地址;W1-1 的结论 (可并行进行,缺工具时记录即可)。
- **交付**: `<ROOT>/iDroid/` (只读基线分支,改动放新分支 `fold/dev`);`<ROOT>/docs/03-build-smoke.md`。
- **验收**: `git rev-parse HEAD` 已记录;fwprep 编译产物存在于 `<ROOT>/artifacts/build/`;各组件编译状态表。
- **耗时**: 0.5 到 1 天
- **阻塞点**: GitHub 网络访问;子模块体积。

#### W1-3 | 硬编码点清单核对与设备画像抽象设计
- **负责人**: 代码实现
- **目标**: 对照基线 3.1/3.2 逐点核对源码行号 (行号可能随 commit 偏移),产出可 grep 的完整清单,并设计 `profiles/*.json` 的 schema 与各模块接入点 (fwprep Go、kernel C++、app Java、gpu-host)。
- **输入物**: W1-2 的源码 (可先用 GitHub 在线浏览起步)。
- **交付**: `<ROOT>/docs/04-hardcode-inventory.md`;`<ROOT>/docs/05-device-profile-design.md`。
- **验收**: 每个硬编码点有 文件:行号、当前值、替换策略、归属画像字段;设计文档含 14,7 回归不变的论证。
- **耗时**: 1 天
- **阻塞点**: 依赖 W1-2 源码到位后核对;设计部分可先行。

#### W1-4 | IPSW / 密钥 / 解包可行性调研 (G1 输入)
- **负责人**: 网络搜索
- **目标**: 确认 `iPhone19,4_27.2.1_24B91034_Restore.ipsw` 的合法下载地址 (官方 CDN 或 ipsw.me)、体积、关键成员名 (system/cryptex 镜像、DeviceTree.v68ap.im4p、内核)、iOS 27 镜像是否需要解密密钥及获取途径、`ipsw` CLI / blacktop 工具对 iOS 27 的支持情况。
- **输入物**: 基线文档;公开网站。
- **交付**: `<ROOT>/docs/06-ipsw-intel.md`。
- **验收**: 每条结论带来源链接与日期;明确标注 已证实 / 推测 / 未找到;给出 G1 的通过建议。
- **耗时**: 0.5 到 1 天
- **阻塞点**: 密钥可得性可能是硬阻塞 (见 R5);不要求下载全量 IPSW,只需 URL/体积/成员列表 (可用 range 请求读 zip 目录)。

#### W1-5 | iOS 27 SpringBoard 灵动岛相关情报 + Tweak 工具链调研
- **负责人**: 网络搜索
- **目标**: 收集 iOS 26/27 的 `SBSystemAperture*`、`SBSAContainerViewController` 等类与方法的公开 class-dump/逆向资料;调研在 Windows 无 macOS 条件下构建 iOS arm64e dylib 的可行方案 (Theos on WSL、darwin-cross toolchain、zig cc、GitHub Actions macOS runner、开源 iOS SDK 头文件来源及许可)。
- **输入物**: 基线文档第 4 节第 3、4 条。
- **交付**: `<ROOT>/docs/07-springboard-and-toolchain-intel.md`。
- **验收**: 列出至少 3 种 Tweak 编译路线,各含优缺点、arm64e + pointer authentication 支持情况、许可风险;推荐 1 条主路线与 1 条备选。
- **耗时**: 1 天
- **阻塞点**: 公开 iOS 27 逆向资料可能稀少;允许用 iOS 18/26 同名类做替代并标注。

#### W1-6 | Mali-G2-Ultra-NX / 玄戒 Vulkan 与社区 PR 调研
- **负责人**: 网络搜索
- **目标**: 精读 iDroid PR #24、#46、#58 与 Issue #28 及后续讨论;检索 Mali-G2-Ultra-NX / Immortalis 新架构 Vulkan 版本、扩展、已知驱动 bug;评估 metal2vulkan / reims-vgpu 需要的最小扩展集与可能缺失项。
- **输入物**: 仓库 Issue/PR 链接;GPU 规格公开资料。
- **交付**: `<ROOT>/docs/08-gpu-vulkan-intel.md`。
- **验收**: 含「必需扩展/特性 checklist」(供探针使用);PR 可直接合入/需改动的判断;每条带来源。
- **耗时**: 1 天
- **阻塞点**: 小米 O3 的 Vulkan 公开信息可能缺失,缺失项标为「真机探针待验证」。

#### W1-7 | 真机一键探针脚本与验收清单 (无真机阶段可 mock 自测)
- **负责人**: 手机联调
- **目标**: 编写手机就绪后 1 分钟内跑完的一键探针 (adb 驱动): `/proc/cpuinfo` Features (是否含 sme/sme2/pauth/FEAT_CPA 相关位)、内核版本、`vulkaninfo` 或等效 (API 版本、扩展、驱动版本)、`dumpsys display` (内外屏分辨率/密度/刷新率)、`dumpsys window`/Jetpack WindowManager 折叠态 (FoldingFeature)、开发者选项/SELinux 状态、可用内存。输出结构化 JSON + 人读摘要。
- **输入物**: 基线;W1-6 的 checklist (无则先用通用清单,后续增量补充)。
- **交付**: `<ROOT>/artifacts/probe/probe.ps1` 与 `probe.sh`;`<ROOT>/artifacts/probe/mock/` (样例输出);`<ROOT>/docs/09-device-acceptance-checklist.md`。
- **验收**: 在 mock 数据上自测通过 (解析 + 判定逻辑);脚本无设备时给出清晰提示不报栈;清单与 M2/M3 验收项一一对应。
- **耗时**: 1 天
- **阻塞点**: 无 (真机输出格式差异在 mock 中标注为假设)。

### 3.2 Wave 2 (依赖 Wave 1 产出)

#### W2-1 | 设备画像落地与 14,7 回归
- **负责人**: 代码实现
- **依赖**: W1-2、W1-3
- **目标**: 按设计把硬编码点改为读取 profile,先只提供 `d27ap-14,7`,保证行为与基线一致。
- **输入物**: 画像设计文档;iDroid 源码。
- **交付**: `fold/dev` 分支提交;`<ROOT>/docs/10-profile-regression.md` (对比 diff 与编译结果)。
- **验收**: 全组件编译通过;生成的 fwprep 配置、sysctl 返回值与改动前逐项一致 (脚本对比)。
- **耗时**: 2 天
- **阻塞点**: kernel 侧在 Windows 本机编译可能需 NDK;无法运行时仅做编译 + 静态对比。

#### W2-2 | IPSW 获取与 arm64e.x1 指令普查 (isa_census 扩展)
- **负责人**: 代码实现
- **依赖**: W1-4 (G1 通过)、W1-1
- **目标**: 下载 24B91034 所需成员,解出 DSC 与内核,扩展 `fw/isa_census.py` 统计 arm64e.x1 切片的 CPA2 (`addpt/subpt/maddpt/msubpt`)、`FEAT_PAuth_LR` 相关指令、SME/SME2 及其他 Armv9.4+ 指令频次,并按「O3 (Armv9.3-A) 是否支持」分类。
- **输入物**: IPSW;`06-ipsw-intel.md`;`fw/isa_census.py`。
- **交付**: `<ROOT>/artifacts/isa-census/report-19,4.json` + `<ROOT>/docs/11-isa-census-report.md`;脚本保存在 `<ROOT>/artifacts/isa-census/`。
- **验收**: 报告含每类指令计数、占比、样例地址、是否可 1:1 重写 (含理由);对 14,7 现有 DSC 重跑得到与基线一致的参考结果 (证明脚本正确);给出 G2 判定建议。
- **耗时**: 2 到 3 天 (含下载)
- **阻塞点**: 密钥、体积 (数 GB)、磁盘空间;若 G1 未过,此卡暂停。

#### W2-3 | 指令重写器原型 (离线、单元测试)
- **负责人**: 代码实现
- **依赖**: W2-2 初步结果 (可在拿到第一批指令类别后即开始)
- **目标**: 参考现有 `loader::rewrite_tpidrro`,实现对 CPA2 指令的 1:1 重写/软模拟桩;以 Arm ARM 编码为依据写编码级单测 (用已知编码构造输入,不依赖真机)。
- **输入物**: 普查报告;Arm 架构手册公开资料;`kernel/loader.cpp`。
- **交付**: `fold/dev` 分支中的重写器模块 + `<ROOT>/artifacts/rewriter-tests/` 测试集;`<ROOT>/docs/12-rewriter-design.md`。
- **验收**: 单测覆盖全部普查中出现的可重写指令类;对 DSC 离线批量改写后统计数据与重写表一致,且不破坏非目标指令 (差异仅限目标位置);不可重写项列清单交总控。
- **耗时**: 3 到 5 天
- **阻塞点**: 语义等价证明 (CPA2 对指针的带检查加法需明确退化语义);无真机无法运行验证,仅能静态 + 模拟器 (如 Unicorn,若不支持新指令则用自建解释器测语义)。

#### W2-4 | V68AP DeviceTree 与 IOKit 依赖分析
- **负责人**: 代码实现
- **依赖**: W1-4 (G1)、W2-2 的解包产物
- **目标**: 解析 `DeviceTree.v68ap.im4p`,列出显示节点 (`disp0/disp1` 或多 mode)、铰链/折叠相关传感器节点、UDC、Touch ID 等节点;对比 d27ap;梳理 `QuartzCore` 补丁偏移新位置;列出 SpringBoard/backboardd 启动所需 IOKit 服务清单。
- **输入物**: 解包产物;`tools/fwprep/registry.go`、`kernel/iokit.cpp`。
- **交付**: `<ROOT>/docs/13-v68ap-devicetree-iokit.md`;`<ROOT>/iDroid/profiles/v68ap-19,4.json` (草案)。
- **验收**: 每个依赖标注 必需/可忽略/可模拟 及证据;给出 G3 判定建议;QuartzCore 偏移给出定位方法与候选值 (标明未经运行验证)。
- **耗时**: 2 到 3 天
- **阻塞点**: G1;iOS 27 镜像格式变化。

#### W2-5 | SpringBoard 灵动岛 Tweak 脚手架 + 编译产物
- **负责人**: 代码实现
- **依赖**: W1-5 (工具链结论)、W1-1
- **目标**: 实现 Tweak 骨架: 运行时探测 `SBSystemAperture*` 类,按配置 (外屏居中/内屏右上坐标与尺寸) 调整布局并可选择隐藏;用 W1-5 推荐的路线编译出 arm64e dylib;提供 `ikernel.args` 注入配置样例 (`--only SpringBoard --guest-env DYLD_INSERT_LIBRARIES=...`)。
- **输入物**: `07-springboard-and-toolchain-intel.md`;基线 3.3。
- **交付**: `<ROOT>/iDroid/tweaks/aperture/` 源码;`<ROOT>/artifacts/tweak/aperture.dylib` (ad-hoc 签名);`<ROOT>/docs/14-tweak-usage.md`。
- **验收**: dylib 可通过 `file`/`otool` 类工具确认为 arm64e Mach-O;符号与 entitlements 说明齐全;代码对找不到类时安全降级 (不崩溃);同时验证 `codesign.cpp` 的 `CS_RESTRICT/CS_REQUIRE_LV` 对 dyld 的影响仅做静态分析并给出 1 行修改建议。
- **耗时**: 3 天
- **阻塞点**: 无 macOS 时的 SDK 与链接;运行时行为待真机。

#### W2-6 | Android 折叠壳层 + hostlink 协议 + gpu-host 动态重建 (编译闭环)
- **负责人**: 代码实现
- **依赖**: W1-2、W1-3
- **目标**: (a) `AndroidManifest.xml` 去除竖屏锁并补 `screenLayout|smallestScreenSize|smallestScreenSize|density` 等 configChanges;(b) 接入 Jetpack WindowManager `FoldingFeature` 与 Display 监听;(c) 新增 hostlink 折叠态/铰链角/面板尺寸控制包;(d) `iokit.cpp` 面板尺寸可变 + IOHID 注入铰链/折叠事件 (模拟)并触发 interest notification;(e) `gpu-host`/`display_out.hpp` 支持运行时尺寸变更重建 `AImageReader` 与窗口配置;(f) `display.c` 联动重算。
- **输入物**: 设计文档;源码。
- **交付**: `fold/dev` 分支提交;`<ROOT>/docs/15-fold-protocol.md` (协议字段、状态机、时序图);`<ROOT>/artifacts/build/` 下 apk/so。
- **验收**: 全链编译通过;协议有主机侧模拟器 (脚本发送折叠事件序列) 与客体侧单测/日志断言;状态机文档覆盖 外屏/内屏/半开 与 异常序列 (重复事件、乱序)。
- **耗时**: 5 到 7 天 (可拆为壳层 / 协议 / gpu-host 三个子任务并行)
- **阻塞点**: 无真机无法验证画面,仅编译与模拟事件;Android NDK/SDK 版本。

#### W2-7 | 探针脚本接入情报与真机验收清单定稿
- **负责人**: 手机联调
- **依赖**: W1-6、W1-7、W2-2/W2-4 的结论
- **目标**: 把 Vulkan 必需扩展 checklist、arm64e.x1 指令需求 (哪些 CPU feature 影响策略)、折叠协议字段并入探针与验收清单;增加「M2/M3 上机剧本」(步骤、期望日志、失败分支)。
- **输入物**: 上述文档;`W2-6` 协议文档。
- **交付**: 更新 `<ROOT>/artifacts/probe/*`、`<ROOT>/docs/09-device-acceptance-checklist.md` v2、`<ROOT>/docs/16-m2-m3-bringup-playbook.md`。
- **验收**: 清单每项有 判定命令、通过阈值、失败后下一步;mock 自测全绿。
- **耗时**: 1 天
- **阻塞点**: 依赖前序文档。

#### W2-8 (可选) | Mali Vulkan 兼容适配预研
- **负责人**: 网络搜索 (情报) + 代码实现 (如需补丁)
- **依赖**: W1-6
- **目标**: 基于 PR #24/#28 评估把 reims-vgpu / metal2vulkan 对 Mali-G2-Ultra-NX 的补丁合入 `fold/dev` 的冲突与改动量,并列出降级 (软件光栅 / 降分辨率 / 关闭特定特性) 配置项。
- **交付**: `<ROOT>/docs/17-gpu-compat-plan.md`;冲突报告。
- **验收**: 给出合入/不合入建议与回退开关设计;真机验证项已纳入探针。
- **耗时**: 2 天
- **阻塞点**: 真机前无法验证。

### 3.3 依赖图

```
Wave 1 (并行):  W1-1  W1-2  W1-3  W1-4  W1-5  W1-6  W1-7
                  |     |     |     |     |     |     |
Wave 2:          W2-1<--+-----+     |     |     |     |
                  W2-6<-+-----+     |     |     |     |
                  W2-2<------------(G1)     |     |     |
                  W2-3<--W2-2(部分) |     |     |     |
                  W2-4<------------(G1)+W2-2解包
                  W2-5<-------------------W1-5+W1-1
                  W2-7<------------------W1-6,W1-7,W2-2,W2-4,W2-6
                  W2-8<------------------W1-6
```

建议排期: Wave 1 约 2 到 3 天;Wave 2 约 1.5 周 (W2-6 与 W2-2/W2-3 为最长路径)。

---

## 4. 风险矩阵与应急回退

评级: 概率 / 影响 取 高、中、低。

| 编号 | 风险 | 概率 | 影响 | 早期信号 | 缓解 | 回退 |
|---|---|---|---|---|---|---|
| **R1** | arm64e.x1 指令覆盖不全: CPA2 (`addpt/subpt/maddpt/msubpt`)、`PAuth_LR` 及其它 Armv9.4+ 指令在 O3 (Armv9.3-A) 上不可执行,重写器漏项导致 SIGILL | 高 | 高 | W2-2 普查出长尾指令;单测中出现无法等价的语义 | 先全量普查再设计;以编码表 + 反汇编双校验;重写覆盖率进 G2 判据;持续用 DSC/内核/Mach-O 全量扫描回归 | C1: SIGILL 陷入 + 软模拟;热点重写 + 冷路径模拟;最差退回轨 A (14,7) 作为交付 |
| **R2** | Windows 无 macOS/Xcode,无法直接编译 iOS arm64e dylib (需 SDK、链接器、签名) | 高 | 中 | W1-1 报告无 clang/SDK;W1-5 找不到合规 SDK | 路线按优先级: (1) GitHub Actions macOS runner 编译并回收产物 (免本地 Mac,需仓库/账号权限);(2) WSL2 + Theos + Linux 交叉 clang + 公开 iOS SDK (注意 Apple SDK 许可,优先 theos/sdks 等社区来源并核对许可);(3) zig cc / LLVM `-target arm64e-apple-ios` + 自备最小头文件,只依赖 libobjc 运行时纯 C 调用 (用 `objc_msgSend`/`class_replaceMethod` 避免 ObjC 语法依赖);(4) 借用云 Mac (MacStadium 等) 临时构建。ad-hoc 签名用 `ldid`(iDroid 不校验证书,无需 TrollStore) | Tweak 先以纯 C + objc runtime 方案实现,降低对 SDK 头文件依赖;最差情况离线先出源码与 CI 工作流,等有 Mac 资源再编 |
| **R3** | V68AP 隐藏硬件依赖: 双屏/铰链传感器、UDC、Touch ID、新 SEP/ANE/ISP 等被 SpringBoard/backboardd/内核扩展隐式依赖,导致启动卡死 | 中 | 高 | W2-4 DeviceTree 出现 14,7 没有的必需节点;启动日志卡在 IOKit match | 逐节点标注 必需/可忽略/可模拟;沿用 iDroid 已有 IOKit 桩机制,对新节点提供空实现或假值;launchd 白名单裁剪新增守护进程 | C2: 回退 14,7 固件 + 折叠壳层伪双屏;或采用 V68AP DeviceTree 的单屏子集 (只启用 disp0) 起步,双屏作为后续迭代 |
| **R4** | Mali-G2-Ultra-NX Vulkan 兼容: 缺扩展 / 驱动 bug / 与 metal2vulkan、reims-vgpu 假设不符,画面花屏或崩溃 | 中 | 高 | W1-6 发现必需扩展缺失;真机探针不达标 | 探针前置 (W1-7) 在真机上线 1 分钟内判定;按 checklist 提供降级开关 (关闭特定特性、降分辨率、切 CPU 渲染链路);复用 PR #24 玄戒 O1 经验 | 切回 CPU 渲染链路 (iDroid 已有 `onFrame` 路径) 先跑通 UI 与折叠逻辑,GPU 路径后补 |
| **R5** | iOS 27 IPSW 镜像加密/密钥不可得,或 24B91034 链接失效/体积不可承受 | 中 | 高 | W1-4 未找到密钥;`ipsw` 对 iOS 27 解密报错 | 提前调研 (W1-4);备选 C3: 其他 iOS 27 机型/版本;可用 range 请求先读成员目录评估 | 轨 B 降为调研,资源并入轨 A |
| **R6** | 无真机,折叠热切换仅靠模拟,真机行为偏差大 | 高 | 中 | M2 首轮出现画面/触摸错位 | 协议与状态机单独文档化;主机侧模拟器可复现事件序列;探针先采集真实 FoldingFeature 数据再修正模型 | 保留手动切换入口 (菜单/按键) 作为兜底 |
| **R7** | `CS_RESTRICT/CS_REQUIRE_LV` 或 dyld-1378 阻止 `DYLD_INSERT_LIBRARIES` | 中 | 中 | W2-5 静态分析提示限制 | 1 行改动移除相关标志 (基线已给出线索);AMFI 0x3FF 已放行 | 改用 `--guest-env` 之外的注入点 (如 launchd plist 或替换二进制) |
| **R8** | 上游 `v0.2` 后续变更导致分支冲突 | 低 | 中 | 上游合并频繁 | 锁定 commit,fold 改动集中在 profile 与独立模块,减少侵入 | 定期 rebase 或维持 fork |
| **R9** | 内存/存储: 内屏 2364x1672 帧缓冲 + 双缓冲 + IPSW 数 GB 占用 | 低 | 中 | 构建/解包磁盘告警 | W1-1 记录磁盘余量;解包只取必需成员 | 降分辨率运行 |

---

## 5. 调度建议与待总控拍板项

1. **同意双轨 + 兜底轨 C**: 是/否。建议: 是。
2. **Wave 1 七张卡同时派发** (W1-1 到 W1-7)。W1-3 的设计部分可先行,源码核对在 W1-2 完成后补齐。
3. **GitHub Actions macOS runner 作为 Tweak 编译主备路线** 是否允许使用 (涉及仓库与账号)?
4. **合规边界**: IPSW/密钥来源仅限合法公开渠道;不得绕过苹果在线认证或分发受版权保护的镜像,产物 (含重写后的 DSC) 不上传公共仓库。
5. **提交约定**: 所有代码改动只进 `iDroid/` 的 `fold/dev` 分支;规划与调研文档放 `docs/`,编号递增。
6. **每日同步格式** (供各成员回报): 完成项 / 产出路径 / 阻塞点 / 需要的决策。

---

## 6. 文档与产物索引 (预留)

| 编号 | 文件 | 来源任务 |
|---|---|---|
| 00 | docs/00-context-baseline.md | 已有 |
| 01 | docs/01-master-plan.md | 本文 |
| 02 | docs/02-env-report.md | W1-1 |
| 03 | docs/03-build-smoke.md | W1-2 |
| 04 | docs/04-hardcode-inventory.md | W1-3 |
| 05 | docs/05-device-profile-design.md | W1-3 |
| 06 | docs/06-ipsw-intel.md | W1-4 |
| 07 | docs/07-springboard-and-toolchain-intel.md | W1-5 |
| 08 | docs/08-gpu-vulkan-intel.md | W1-6 |
| 09 | docs/09-device-acceptance-checklist.md | W1-7 / W2-7 |
| 10 | docs/10-profile-regression.md | W2-1 |
| 11 | docs/11-isa-census-report.md | W2-2 |
| 12 | docs/12-rewriter-design.md | W2-3 |
| 13 | docs/13-v68ap-devicetree-iokit.md | W2-4 |
| 14 | docs/14-tweak-usage.md | W2-5 |
| 15 | docs/15-fold-protocol.md | W2-6 |
| 16 | docs/16-m2-m3-bringup-playbook.md | W2-7 |
| 17 | docs/17-gpu-compat-plan.md | W2-8 |
