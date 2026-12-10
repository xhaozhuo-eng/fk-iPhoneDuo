# 5B 客体机型与 V68AP 启动缺口

5B 的在机版本为 6be8907。第二轮覆盖前、过渡中、闭合后和恢复展开后分别记录 48、53、60、197 个 IDFB 帧头，尺寸均为 1170×2532。该版本按 D27AP 构建。后续 8fcbd7b 的横向面板选择和 fe1d635 的 GPU 管线准入也沿用 D27AP 固件。横向帧尺寸和客体产品身份可以独立变化。

| 选择位置 | D27AP 默认包 | V68AP 画像 |
|---|---|---|
| scripts/build-apk.sh 的 DEVICE_PROFILE、包内 assets/profiles/active.txt | d27ap-14,7 | v68ap-19,4 |
| DeviceProfile.load → FirmwareDownload → FirmwareInstall 的 fwprep --profile | iPhone14,7，24B156，DeviceTree.d27ap.im4p | iPhone19,4，24B91034，DeviceTree.v68ap.im4p |
| gen-profile.py 生成内核常量，bsd_sysctl.cpp 报告 hw.machine 和 hw.model | iPhone14,7 / D27AP，T8110 | iPhone19,4 / V68AP，T8160 |
| fwprep/registry.go 用所选树生成 registry.bin，ikernel 的 IOKit 读取注册表 | chip-id 0x8110，board-id 0x0E | chip-id 0x8160，board-id 0x0E |
| 缓存及默认面板 | arm64e，1170×2532 @ 460 | arm64e_x1，外屏 1398×2034 @ 460，内屏物理 1878×2670 @ 430 |

两款的 board-id 相同。新启动日志记录 ikernel 的编译画像、产品、板型、CPU、构建号及缓存名。已安装根目录的独立证据是 SystemVersion.plist 的 ProductBuildVersion、registry.bin 和实际缓存家族。Kernel.hasFirmware 仅检查 launchd，跨画像迁移须准备独立客体根目录及对应数据卷，避免复用旧根。

## V68AP 的 Mac 本地准备

1. docs/13 的原始核验记录把 24B91034 对应到 iPhone19,4 / V68AP。按画像的官方 IPSW 成员表，在忽略目录 fold-workspace/firmware/24B91034 存放 System 卷 141-28898-100.dmg.aea、OS Cryptex 141-28400-104.dmg.aea 及 Firmware/all_flash/DeviceTree.v68ap.im4p。按 ZIP 中央目录提取原始成员。kernelcache.release.v6x-pandia 和 BuildManifest 用于核对身份，客体执行的是项目的 ikernel。本次 Mac 固件工作目录已有 OS Cryptex 和 x1 子缓存，未见 System 卷或该原始设备树。
2. 在 Mac 用本地 fwprep 的 --profile v68ap-19,4 registry 命令从 V68 的 IM4P 生成注册表。画像已清零两项 Exclave 属性、剔除四个冗余基带或无线节点，保留 dispsec。当前仅 disp0 发布 framebuffer 服务；独立内屏服务和 SpringBoard 切换后的重新布局仍待验证。
3. docs/11 已从该构建的 x1 缓存定位 QuartzCore 两个符号，并查实 18 个重定位映射为 v5。尚缺针对这些函数验证过的原指令、替换指令和运行语义。画像 patchSets 为空，打包、fwprep 安装和 ikernel 加载均会拒绝。目标宿主是否能执行启动路径上的 arm64e.x1 指令也未闭环。这些属于移植工作，现有证据没有指向 Apple 漏发板级文件。
4. 补齐并验证上述项后，在隔离的 Mac 构建目录用 scripts/gen-profile.py 选择 V68 JSON，更新编译头和 fwprep 目录，重编 ikernel、GPU host 和 fwprep，再用 DEVICE_PROFILE=v68ap-19,4 打包。用同一固件准备客体根目录，从启动日志、hw.machine、hw.model 和首帧尺寸分别验收身份与绘制。当前交付包使用 D27AP。
