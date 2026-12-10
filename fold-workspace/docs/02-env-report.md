# 环境体检报告

- 检测时间：2026-12-10 11:47 +08:00，Windows PowerShell 5.1。
- 结构化实跑输出：`artifacts/env/env-report.json`；重复运行脚本可更新。
- 可重复脚本：`artifacts/env/check-env.ps1`，不安装、不联网、不改系统配置。
- Windows 11 10.0.26100。D 盘剩余约 138,379,000,000 bytes（128.9 GiB）。

| 工具/能力 | 实测 | 结论 |
|---|---|---|
| Go | Windows 不在 PATH，常见安装路径未发现；Ubuntu WSL 未安装 | 缺失，阻断 fwprep 编译 |
| Android SDK | E:\dev\android-sdk；platform android-35/android-36；Build Tools 35/36 | 可用 |
| NDK | 28.2.13676358；Clang 19.0.1；arm64-v8a 工具链存在 | 可用，ikernel 编译成功 |
| JDK | Temurin OpenJDK/Javac 17.0.21，E:\dev\jdk-17 | 可用 |
| CMake / Ninja | CMake 3.22.1、Ninja 1.10.2，SDK 子目录未加入 PATH | 可用，显式路径执行 |
| Python / uv | Python 3.12.10；uv 0.13.10 | 可用 |
| Git | 2.55.0.windows.5 | 可用 |
| Clang/LLVM | Android NDK Clang 19.0.1 | 可用 |
| ipsw / ldid | Windows 未发现 | 缺失；团队 Mac 后续走 Xcode |
| 7-Zip | 23.01 x64 | 可用 |
| adb | 1.0.41；platform-tools 37.0.1 | 可用，PATH 首选桌面版本；SDK 自带副本也存在 |
| WSL | Ubuntu 26.04.1 LTS + docker-desktop；内核 6.18.58.1 WSL2。Ubuntu 有 python3/git，没有 Go、Java、CMake、Ninja、uv、clang、ipsw、ldid、7z、adb | 有 WSL，但不是构建环境 |
| D 盘 | 约 128.9 GiB 可用 | 足以暂存数十 GB 固件并保留余量 |

环境脚本记录工具命令路径/版本、Android SDK/NDK、WSL 发行版工具路径/缺失项、各盘剩余字节。缺失项使用 status=missing。

## G0 环境门

**判定：不通过，待补 Go 后重判。** NDK/JDK/CMake/Ninja 已具备，ikernel arm64-v8a 构建成功；但 Go 缺失导致 fwprep smoke 未通过。Go 1.26.0 便携下载未完整结束，故没有把半成品工具链用于构建。APK 构建也未完成，详见 03。D 盘空间充足。

## iOS arm64e 初步可行性

Windows 不要求交叉构建。团队 Mac 后续用 Xcode 与 iPhoneOS SDK 原生构建 arm64e；Windows 承担 Android/NDK、Go、profile 与资源整理。本轮没有访问 Mac，故路线尚未实测。

## G0 补齐复判（2026-12-10 12:08 +08:00，总控执行）
- 已在 D 盘安装便携版 **Go 1.26.12**（D:\iPhone-18-Fold\tools\go\bin\go.exe），并配置 GOPATH/GOCACHE/GOMODCACHE 全部位于 D:\iPhone-18-Fold\tools\（零 C 盘占用）。
- 已在 D 盘安装 **lacktop/ipsw v3.1.761**（D:\iPhone-18-Fold\tools\ipsw\ipsw.exe），原生支持 iOS 27 dyld_shared_cache_arm64e_x1 与 YAA FLG2。
- 使用 NDK Clang 19.0.1（GOOS=android GOARCH=arm64 CGO_ENABLED=1）成功交叉编译 	ools/fwprep → D:\iPhone-18-Fold\artifacts\build\fwprep-android-arm64（11,061,416 B，退出码 0）。
- **G0 决策门重判：通过（PASS）**；结合 W1-4 的 **G1 通过（PASS）**，里程碑 **M0（离线就绪）全部 6 项验收达标**，正式放行 Wave 2。