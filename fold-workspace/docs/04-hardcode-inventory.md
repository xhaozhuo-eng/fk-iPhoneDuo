# 硬编码点核对清单

日期：2026-12-10。基于 D:\iPhone-18-Fold\iDroid，HEAD `aae91ced6c1ca934e84fab50df2b6d8085d6e25a`，`fold/dev`。本轮只盘点，没有改业务代码。使用 rg 对目标身份、build、chip id、面板尺寸/ppi、固件成员、共享缓存名与补丁偏移进行检索。

## 运行时配置点

| 文件:行 | 当前值/作用 | 替换策略与画像字段 |
|---|---|---|
| app/src/dev/idroid/panel/FirmwareDownload.java:37 | VERSION=27.2.1、BUILD=24B156、DEVICE=iPhone14,7、DEVICE_NAME=iPhone 14 | `firmware.productVersion/build`、`identity.product/deviceName` |
| FirmwareDownload.java:38-40 | Apple CDN URL 与 iPhone14,7 IPSW 文件名 | `firmware.ipswUrl/ipswFileName/archiveSizeBytes` |
| FirmwareDownload.java:41-43 | archive=11435790353 bytes；system=141-10327-223.dmg.aea、8388608000 bytes；cryptex=141-09773-235.dmg.aea、2415919104 bytes；DeviceTree.d27ap.im4p，51588 bytes | `firmware.members.{system,cryptex,deviceTree}.{path,sizeBytes,crc32}`，Java 与 Go 共用清单 |
| tools/fwprep/install.go:17-19 | 同上三个固件成员名 | 删除重复常量，从 profile members 读取 |
| tools/fwprep/registry.go:203 | chip-id=0x8110 | `soc.chipId`，V68AP 值待实证 |
| registry.go:437-440 | 只处理 `disp0` 并注册 IOMobileFramebufferShim | `display.services[]` 描述节点与类；允许 0..N 个 |
| registry.go:445,449 | board=D27AP、model=iPhone14,7、compatible 含 D27AP/iPhone14,7/AppleARM | `identity.board/model/compatible[]` |
| kernel/bsd_sysctl.cpp:57 | Darwin 27.2.0、xnu-13432.42.3~28、RELEASE_ARM64_T8110 与日期 | `os.kernelRelease/kernelBuild/kernelDate/releaseArch` |
| bsd_sysctl.cpp:69 | kern.osversion=24B156 | `firmware.build` |
| bsd_sysctl.cpp:100,110-111,136 | hw.target/model=D27AP；machine/product=iPhone14,7 | `identity.board/model/product` 分别映射 |
| kernel/iokit.cpp:62-63 | primary panel 1170×2532，460 ppi | `display.panels[].widthPx/heightPx/ppi` |
| iokit.cpp:536 | `IOService:/D27AP/...` 平台路径 | 运行时路径从 `identity.board` 组装；先确认具体匹配语义 |
| iokit.cpp:1170 | 数字化仪 2 mm rim，以 ppi/宽高换算 | `display.touchInsetMm`，默认 2 |
| iokit.cpp:1789-1797 | IOKit 应答 1170×2532@460ppi 与毫米值 | 从活动面板统一读取 |
| app/src/dev/idroid/panel/PanelView.java:42-43,135 | 无首帧时默认比例 1170f/2532f | `display.primaryPanel.aspectRatio`；无 profile 才回退 d27ap |
| gpu/host/gpu-host.cpp:2679,2687,2760 | 初始 mode=1170×2532；`--mode WxH` 覆写并启动 display | `display.initialMode`，保留 CLI 覆盖优先级；热 resize 需另加 hostlink 与 surface 重建 |
| tools/fwprep/cache.go:59 | QuartzCore offset 0x184301BB4，预期 D503237F，改分支 | `firmware.patchSets[]` 按 build、架构、image UUID/hash 选择并校验 expected bytes |
| cache.go:61 | offset 0x1846BA540，写 D2800000/D65F03C0 | 同上；未知固件拒绝 patch |
| kernel/loader.cpp:188-189 | C++ 再存相同偏移与指令 | Go/C++ 同一 patch 清单或生成头，防数据漂移 |
| tools/fwprep/cache.go:173,265,290,293,298 | glob/正则支持 `dyld_shared_cache_arm64e*` 与变体 | `firmware.dyldCache.prefix`、版本匹配策略 |
| kernel/loader.cpp:67,174-176,444,448,502 | `dyld_shared_cache_arm64e` 文件名与 Cryptex 固定路径 | `firmware.dyldCache.{prefix,baseName,relativePath}` |

## 非运行时但相关命中

| 文件:行 | 命中 | 处理 |
|---|---|---|
| tools/fwprep/data_test.go:92,110-114 | 24B156 测试断言 | 保留为 d27ap fixture，增加 v68ap fixture，不要把 oracle 替换成运行时 profile |
| kernel/bsd_sysctl.cpp:3、iokit.cpp:62,1789 | 设备注释 | 可注明来源画像，不作为执行数据 |
| gpu/README.md:131,172 | 1170×2532 示例/录制样本 | 文档基准样例，标清设备即可 |
| gpu/patches/reims-vgpu.patch:3555,3793 | iPhone14,7 / 24B156 注释 | 作为历史来源保留；新 build 需独立验证 |
| kernel/gen/mig_names.inc:258,622 | 数字 3460 | MIG 消息编号，与显示无关 |

上述是题定目录中显式目标字符串的检索结果，不代表间接派生值已全盘排除。Wave 2 应补 AST/数据流扫描、URL/CRC 和 IORegistry 字符串审计，并覆盖 patch 偏移的 build/image 校验。
