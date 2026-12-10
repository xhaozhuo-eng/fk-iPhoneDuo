# W1-4：`iPhone19,4` IPSW / AEA 密钥 / 解包工具可行性调研（G1 决策门输入）

> 撰写人：网络搜索 | 查证日期：2026-12-10 | 对应任务：W1-4（决策门 G1 输入）  
> 合规声明：本调研所有固件元数据与公开密钥 URL 均来自苹果官方公开 CDN 及合法公开固件索引（IPSW.me / AppleDB），未下载 13 GB 完整 IPSW（仅通过 HTTP `Range` 读取数十 KB 的 ZIP 目录、`BuildManifest.plist` 及 AEA 头部），不涉及任何绕过苹果在线认证的行为。

---

## 1. 核心结论与 G1 决策门建议

**G1 决策门建议：通过（PASS），立即放行 Wave 2 的 W2-2（指令普查）与 W2-4（V68AP DeviceTree / IOKit 分析）。**

| 评估维度 | 查证结论 | 置信状态 | 对轨 B 影响 |
|---|---|---|---|
| **官方 CDN 可达性与签名状态** | `iPhone19,4_27.2.1_24B91034_Restore.ipsw` 官方链接有效（HTTP 200，支持 `Accept-Ranges: bytes`），当前仍处于苹果签名状态（`signed: true`） | **已证实** | 零下载阻塞，支持断点续传与按需成员提取 |
| **AEA 加密镜像密钥可得性** | 全部 4 个 `.dmg.aea` 成员均为 `AEA1` / `profile=1`，头部均内置公开 `com.apple.wkms.fcs-key-url`，实测全部返回 **HTTP 200 + 241 B 合法 PKCS#8 P-256 PEM 私钥** | **已证实** | **无密钥硬阻塞**；与 `tiann/iDroid` 现有 `tools/fwprep/aea` 机制完全一致，无需真机或社区泄露密钥 |
| **明文关键成员可得性** | `DeviceTree.v68ap.im4p`、`kernelcache.release.v6x-pandia`、`141-28395-112.dmg`（AppOS Cryptex）、`BuildManifest.plist` 均直接存在于 ZIP 目录中 | **已证实** | W2-4 可在几秒内通过 Range 或局部解压拿到 DeviceTree 与内核 |
| **`blacktop/ipsw` CLI 兼容性** | 最新版 `v3.1.761`（2026-12-09）已合并 `arm64e_x1` 共享缓存与 cryptex 支持（`c72243f1`）及 YAA `FLG2` 修复（`dde4ee5b`） | **已证实** | 离线解包与 `arm64e_x1` 分析工具链已就绪 |
| **`tiann/iDroid` `fwprep` / `loader.cpp` 兼容性** | `fwprep/aea` 已内置 `ipsw v3.1.758` 解密逻辑，可直接解密；但 **`cache.go` 正则与 `loader.cpp` 文件名硬编码了 `dyld_shared_cache_arm64e`（会漏掉 `_x1` 后缀）**，且 QuartzCore 补丁偏移为 `24B156` 专用 | **已证实** | 属明确可改的工程项（W2-1/W2-2/W2-4 范围内），非阻塞性障碍 |
| **`arm64e_x1` DSC Slide Info 版本** | `fwprep/cache.go` 仅支持 Slide Info v5；`24B91034` 的 `dyld_shared_cache_arm64e_x1` 是否仍为 v5 尚未下载完整 Cryptex 验证 | **未找到 / 待 W2-2 实测** | 若变更版本需补丁 `applySlideV5`，可直接在 W2-2 阶段判定 |

---

## 2. `iPhone19,4`（iPhone Duo）iOS 27.x 官方 IPSW 全量目录

截至 2026-12-10，通过 IPSW.me v4 API 与 AppleDB API 核实，`iPhone19,4`（设备名 `iPhone Duo`，主板 `V68AP`，SoC `A20 Pro / t8160`，CPID `0x8160` / `33120`，BDID `0x0E` / `14`，架构 `arm64e.x1`）共有 3 个正式版 IPSW 构建（状态：**已证实**）：

| iOS 版本 | Build | 发布日期 (UTC) | 文件名 | 精确体积 | 签名状态 | SHA-256 | 官方 Apple CDN 下载地址 |
|---|---|---|---|---|---|---|---|
| **27.2.1**（目标） | **`24B91034`** | 2026-11-09 | `iPhone19,4_27.2.1_24B91034_Restore.ipsw` | `13,445,557,143` B（12.52 GiB / 13.45 GB） | **Signed** | `fd1fa0b2634c5cf8db44a7578890ce4bddd3852ca03bb99d4ebe6b2c36382645` | `https://updates.cdn-apple.com/2026FallFCS/a553d457-a2b6-4b9d-86f9-2f9d67631fd6/iPhone19,4_27.2.1_24B91034_Restore.ipsw` |
| 27.2 | `24B91020` | 2026-10-26 | `iPhone19,4_27.2_24B91020_Restore.ipsw` | `13,445,574,515` B（12.52 GiB） | Unsigned | `3ead7e3d80ca594ee37accc5ad38e6764fd5dca24aa696fe5916909bce085a59` | `https://updates.cdn-apple.com/2026FallFCS/8d0335dc-f553-4d16-b07b-28951fde8f9e/iPhone19,4_27.2_24B91020_Restore.ipsw` |
| 27.1 | `24A94425` | 2026-10-22 | `iPhone19,4_27.1_24A94425_Restore.ipsw` | `12,724,731,538` B（11.85 GiB） | Unsigned | `58fbfda85615e90221136d55288f64c9f41386510f8cd77feb8c9d20cc0a782e` | `https://updates.cdn-apple.com/2026FallFCS/3f41a447-d8a6-48ae-83ae-056a64f57fd4/iPhone19,4_27.1_24A94425_Restore.ipsw` |

补充校验和（`24B91034`，**已证实**）：
- MD5：`eed156c2d0cf6f0b775caad256c00d17`
- SHA-1：`92363475465b48ae8e587914347daf12838c690f`
- 同步查得 `24B91034` 全量 OTA AEA（`10,066,329,600` B，AppleDB 已公开对称解密密钥 `decryptionKey`），但本项目优先使用完整 IPSW（与 `fwprep` 流程完全一致）。

**来源**：
- IPSW.me Device API（2026-12-10 实测）：https://api.ipsw.me/v4/device/iPhone19,4?type=ipsw
- AppleDB Device 元数据（2026-12-10 实测）：https://api.appledb.dev/device/iPhone19,4.json
- AppleDB `24B91034` 固件清单（2026-12-10 实测）：https://api.appledb.dev/ios/iOS;24B91034.json

---

## 3. `iPhone19,4_27.2.1_24B91034_Restore.ipsw` 内部关键成员清单

2026-12-10 直接对官方 Apple CDN 发起 HTTP `HEAD` + `Range` 请求，读取了该 IPSW 的 ZIP64 中央目录（共 **188 个成员**，中央目录位于偏移 `13,445,539,424`，大小 `17,621` B），并在线解压校验了 `Restore.plist` 与 `BuildManifest.plist`（状态：**已证实**）：

### 3.1 `Restore.plist` 硬件标识确认
- `ProductVersion`: `27.2.1`
- `ProductBuildVersion`: `24B91034`
- `SupportedProductTypes`: `['iPhone19,4']`
- `DeviceMap`: `BoardConfig='v68ap'`, `Platform='t8160'`, `CPID=33120 (0x8160)`, `BDID=14 (0x0E)`

### 3.2 `BuildManifest.plist` 映射与关键成员表

| 角色（`BuildManifest.plist` 键） | IPSW 内精确成员路径 | ZIP 压缩方式 | 压缩体积 (B) | 解压体积 (B) | 是否 AEA 加密 | 备注 |
|---|---|---|---|---|---|---|
| **系统根镜像（`OS`）** | `141-28898-100.dmg.aea` | Store (`0`) | `9,529,458,688` | `9,529,458,688`（8.875 GiB） | 是（AEA1） | APFS 系统卷；ZIP Store 支持零拷贝 `SectionReader` 原地流式读取 |
| **OS Cryptex（`Cryptex1,SystemOS`）** | `141-28400-104.dmg.aea` | Store (`0`) | `2,415,919,104` | `2,415,919,104`（2.250 GiB） | 是（AEA1） | **内含 `dyld_shared_cache_arm64e_x1*`**（W2-2 核心目标，只需单独 Range 下载 2.25 GiB 即可做指令普查） |
| **App Cryptex（`Cryptex1,AppOS`）** | `141-28395-112.dmg` | Deflate (`8`) | `8,957,299` | `16,777,216`（16 MiB） | **否** | 明文 DMG |
| **恢复系统（Recovery `OS`）** | `141-28683-110.dmg.aea` | Store (`0`) | `260,046,848` | `260,046,848`（248 MiB） | 是（AEA1） | RecoveryOS APFS 卷 |
| **辅助 AEA 镜像** | `141-27521-110.dmg.aea` | Store (`0`) | `553,648,128` | `553,648,128`（528 MiB） | 是（AEA1） | 附带 `.integrity_catalog` 与 `.trustcache` |
| **设备树（`DeviceTree`）** | `Firmware/all_flash/DeviceTree.v68ap.im4p` | Deflate (`8`) | `74,466` | `74,522`（72.8 KiB） | **否** | 明文 IM4P（W2-4 直接解析） |
| **内核缓存（`KernelCache`）** | `kernelcache.release.v6x-pandia` | Deflate (`8`) | `23,995,868` | `24,016,072`（22.9 MiB） | **否**（LZFSE 压缩 IM4P） | 注意命名含 **`v6x-pandia`**（非 `iphone19`） |
| **RestoreRamDisk（Erase / Update）** | `141-28940-111.dmg` / `141-29011-110.dmg` | Deflate (`8`) | ~188–190 MB | ~245–247 MB | **否** | — |
| **Exclave Core（辅助观察）** | `Firmware/image4/exclavecore_bundle.v68.RELEASE.im4p` | Deflate (`8`) | `12,374,474` | `33,521,898` | — | V68AP Exclave 固件（W2-4 需核查是否有必需 IOKit 依赖） |
| **清单文件** | `BuildManifest.plist` / `Restore.plist` | Deflate (`8`) | `41,976` / `441` | `879,262` / `1,095` | **否** | — |

> **工程提速提示（已证实）**：由于 `141-28400-104.dmg.aea`（2.25 GiB）采用 ZIP Store（`method=0`，Local Header 偏移 `562,605,525`），W2-2 做 `arm64e_x1` 指令普查时，甚至可以先仅通过 HTTP Range 拉取该 2.25 GiB 成员 + 73 KiB `DeviceTree.v68ap.im4p` + 23 MiB `kernelcache.release.v6x-pandia`，无需一次性下载全部 12.52 GiB IPSW。

---

## 4. AEA 加密格式与密钥获取实测

2026-12-10 通过 HTTP Range 读取了 IPSW 内全部 4 个 `.dmg.aea` 文件的前 4,096 字节，解析其 AEA 头部与 `auth-data` TLV 字段，并对每个 `com.apple.wkms.fcs-key-url` 发起实时 HTTPS GET 请求（状态：**已证实**）：

| `.dmg.aea` 成员 | Magic | Profile 字段 | `auth-data` 键列表 | `com.apple.wkms.fcs-key-url` 实测结果 |
|---|---|---|---|---|
| `141-28898-100.dmg.aea`（OS） | `AEA1` | `0x00000001`（Profile 1: SymmetricEncryption） | `com.apple.wkms.url`, `com.apple.wkms.auth-data`, `saksKey`, `com.apple.wkms.fcs-response`, `com.apple.wkms.fcs-key-url` | `https://wkms-public.apple.com/fcs-keys/6AjFIp7lce5yrjErUtsfvXYRm9UOIuM9bPzKbEBHq5Q=` → **HTTP 200（241 B，合法 `BEGIN PRIVATE KEY` PEM）** |
| `141-28400-104.dmg.aea`（Cryptex OS） | `AEA1` | `0x00000001` | 同上 | 同 URL → **HTTP 200（241 B，PEM=True）** |
| `141-28683-110.dmg.aea`（Recovery OS） | `AEA1` | `0x00000001` | 同上 | 同 URL → **HTTP 200（241 B，PEM=True）** |
| `141-27521-110.dmg.aea` | `AEA1` | `0x00000001` | 同上 | 同 URL → **HTTP 200（241 B，PEM=True）** |

### 与 `tiann/iDroid` `tools/fwprep/aea` 解密机制比对（**已证实**）
- 检查本地 `D:\iPhone-18-Fold\iDroid\tools\fwprep\aea\aea.go`：该包直接裁剪自 `github.com/blacktop/ipsw v3.1.758` 的 `pkg/aea`。
- `Metadata.GetPrivateKey()` 从 AEA 头部读取 `com.apple.wkms.fcs-key-url` 并发起普通 `http.Get()` 获取 PKCS#8 ECDSA P-256 私钥 PEM。
- `Metadata.DecryptFCS()` 使用 `crypto/hpke`（`DHKEM(P-256)` + `HKDF-SHA256` + `AES-256-GCM`）解包 `com.apple.wkms.fcs-response` 中的 `enc-request` + `wrapped-key`，得到 32 字节对称主密钥，再通过 HKDF + AES-CTR 逐 Cluster/Segment 解密并校验 SHA-256/Murmur64。
- **结论**：`24B91034` 的全部 4 个 `.dmg.aea` 与 `24B156` 的加密/取钥链路**完全一致**，历史上 iOS 26.5 beta 2 曾出现过的 `fcs-key` 403 问题（[blacktop/ipsw#1174](https://github.com/blacktop/ipsw/issues/1174)）在 iOS 27.2.1 正式版上**不存在**。

---

## 5. `blacktop/ipsw` CLI 与 `tiann/iDroid` `fwprep` 兼容性核查

### 5.1 `blacktop/ipsw` 对 iOS 27 / `arm64e_x1` / `V68AP` 支持现状（**已证实**）
- 最新稳定版：**`v3.1.761`**（2026-12-09 发布，来源：https://github.com/blacktop/ipsw/releases）。
- **关键修复记录**：
  1. **`arm64e_x1` 共享缓存与 Cryptex 原生支持**（commit `c72243f1`，2026-09-09，`feat(dyld): handle arm64e_x1 shared caches and cryptexes`）：
     - iOS 27 `iPhone19,x`（A20/A20 Pro）的共享缓存文件名为 **`dyld_shared_cache_arm64e_x1`**（含下划线 `_x1`），15 字节文件头魔数缩短为 **`dyld_v1arm64ex1`**。
     - 修复了 [blacktop/ipsw#1330](https://github.com/blacktop/ipsw/issues/1330)（`unrecognized dyld shared cache magic`）并扩展了 `cryptex-system-arm64e_x1` 匹配模式。
  2. **YAA `FLG2` 字段支持**（commit `dde4ee5b`，2026-03-03，修复 [blacktop/ipsw#1099](https://github.com/blacktop/ipsw/issues/1099)）。
  3. **iOS 27 IPSW 提取注意事项**（[blacktop/ipsw#1331](https://github.com/blacktop/ipsw/issues/1331)）：
     - 纯 Go 实现的 `ipsw extract --dyld` / `ipsw extract --dtree` / `ipsw extract --kernel` / `ipsw fw aea` 可在 Windows/Linux/macOS 直接解包；
     - 仅当在 macOS 上调用苹果原生 `dsc_extractor` 做 `ipsw dyld split` 时需要 Xcode 27 / 27.2 beta（本项目离线分析优先用 `ipsw` 纯 Go 解析或扩展 `fw/isa_census.py` 直接读取 DSC，不强依赖 Xcode `dyld split`）。

### 5.2 `tiann/iDroid` `fwprep` 与 `kernel/loader.cpp` 对 `24B91034` / `arm64e_x1` 的缺口（**已证实**）

直接审计本地 `D:\iPhone-18-Fold\iDroid\tools\fwprep\` 与 `kernel\loader.cpp` 后，确认以下 5 处精确兼容点：

| 位置 | 现状 | 对 `iPhone19,4`（`24B91034`）兼容性 | Wave 2 改造要求 |
|---|---|---|---|
| `tools/fwprep/aea/*` | 裁剪自 `blacktop/ipsw v3.1.758` | **直接兼容**（`AEA1` + `profile=1` + `fcs-key-url`） | 无需修改加密逻辑 |
| `tools/fwprep/cache.go:L290` | `cacheFileName = regexp.MustCompile("^dyld_shared_cache_arm64e(\\.[0-9]+(\\.dyld[a-z]+)?)?$")` | **不兼容**：会过滤掉 `dyld_shared_cache_arm64e_x1` 及分片 `.01`~`.NN` | 扩展正则或改为按 Device Profile 的 `dsc_name` 匹配（`dyld_shared_cache_arm64e(_x1)?`） |
| `kernel/loader.cpp:L67, L174, L444, L502` | 硬编码字符串 `"dyld_shared_cache_arm64e"`；但 L87 魔数检查仅比对前 7 字节 `"dyld_v1"` | **文件名不兼容 / 魔数兼容**（`"dyld_v1arm64ex1"` 前 7 字节仍为 `"dyld_v1"`） | 通过 Device Profile 参数化 DSC 基名，并检查 Mach-O `CPU_SUBTYPE_ARM64E` / subtype 12 兼容处理 |
| `tools/fwprep/cache.go:L50-59` | 硬编码 `24B156` QuartzCore 补丁地址（`0x184301BB4`、`0x1846BA540`） | **不兼容**（不同 Build 偏移必变） | W2-4 解出 `24B91034` DSC 后重新定位 `AccelServer::renderer()` 与 `CAMetalContextCreate()` |
| `tools/fwprep/cache.go:L99` | 仅处理 `slide info v5` | **待 W2-2 解包后验证** | 若 `arm64e_x1` 升级为 v6 需补实现 |
| `tools/fwprep/install.go:L15-19` | 硬编码 `iPhone14,7` 成员名与 `DeviceTree.d27ap.im4p` | **不兼容** | W2-1 抽离到 `profiles/v68ap-19,4.json` |

---

## 6. 兜底轨 C3 备选参考（仅作预案，当前无需启用）

尽管 G1 建议直接通过 `24B91034`，本调研同步核实了同代 A20 Pro（`arm64e_x1`）的备选固件（来源：IPSW.me API，2026-12-10，**已证实**）：
- `iPhone19,2`（iPhone 18 Pro，`V63AP`）：iOS 27.2.1 / **`24B156`**（Signed，13,722,853,603 B）
- `iPhone19,3`（iPhone 18 Pro Max US，`V64AP`）：iOS 27.2.1 / **`24B156`**（Signed，13,722,853,603 B）
- `iPhone19,7`（iPhone 18 Pro Max，`V64sAP`）：iOS 27.2.1 / **`24B156`**（Signed，13,722,853,603 B）

**策略意义**：若 W2-4 发现 `V68AP`（iPhone Duo）存在难以绕过的双屏/铰链/Exclave 专属启动硬依赖，而仍希望验证 `arm64e_x1` 指令重写器，可先拿 `iPhone19,2`（同为 A20 Pro `arm64e_x1`，且与当前 `iDroid` 基线同属 **`24B156`** Build 分支）做指令重写器单因素对照测试；而若只是为了跑通折叠体验，则按主规划采用兜底 C2（`iPhone14,7` + 折叠壳层 + Tweak）。

---

## 7. 参考来源汇总（均于 2026-12-10 核实）

1. IPSW.me `iPhone19,4` API：https://api.ipsw.me/v4/device/iPhone19,4?type=ipsw
2. AppleDB `iPhone19,4` 设备条目：https://api.appledb.dev/device/iPhone19,4.json
3. AppleDB `24B91034` 固件清单：https://api.appledb.dev/ios/iOS;24B91034.json
4. Apple 官方 CDN `iPhone19,4_27.2.1_24B91034_Restore.ipsw`（HTTP HEAD + Range 实测）：https://updates.cdn-apple.com/2026FallFCS/a553d457-a2b6-4b9d-86f9-2f9d67631fd6/iPhone19,4_27.2.1_24B91034_Restore.ipsw
5. Apple WKMS 公开 FCS Key 实测地址：https://wkms-public.apple.com/fcs-keys/6AjFIp7lce5yrjErUtsfvXYRm9UOIuM9bPzKbEBHq5Q=
6. `blacktop/ipsw` 发布页与 `arm64e_x1` 提交：https://github.com/blacktop/ipsw/releases 、https://github.com/blacktop/ipsw/commit/c72243f1 、https://github.com/blacktop/ipsw/issues/1330 、https://github.com/blacktop/ipsw/issues/1331 、https://github.com/blacktop/ipsw/issues/1099 、https://github.com/blacktop/ipsw/issues/1174
7. 本地 `tiann/iDroid` 源码：`D:\iPhone-18-Fold\iDroid\tools\fwprep\aea\aea.go`、`tools\fwprep\cache.go`、`kernel\loader.cpp`
