# iDroid 离线构建 Smoke

日期：2026-12-10。仓库 tiann/iDroid，HEAD `aae91ced6c1ca934e84fab50df2b6d8085d6e25a`。`v0.2` 指向 `75defda15f4515cccd132eff9601bb7662e8d245`，不是 HEAD；`fold/dev` 与 main 同指当前基线。main 工作树 clean。`git submodule status` 无输出，没有子模块。未修改业务源文件。CMake 中间物放在 artifacts/build，APK 脚本临时目录在仓库 ignored 的 build/。

| 组件 | 状态 | 命令与耗时 | 结果/阻塞 |
|---|---|---|---|
| kernel/ikernel | PASS | CMake 3.22.1 + Ninja 1.10.2；NDK 28.2.13676358，arm64-v8a API 33，约 12 秒 | 29/29 编译链接成功，有 ignored return value 与 unused const 警告。产物 `artifacts/build/ikernel-android-arm64` |
| tools/fwprep | BLOCKED | `cd tools/fwprep && go build -trimpath -o <artifact>/fwprep.exe .`；不到 1 秒即失败 | Windows 与 Ubuntu WSL 都无 Go。Go 1.26.0 便携包 GET 超过 60 秒无响应，仅留下 20,934,512-byte 不完整 ZIP，已删除；无法解压或构建，未伪造 exe |
| Android app/APK | FAIL（部分到位） | Git Bash 下 `scripts/build-apk.sh`；约 2 秒 + 4 秒 | 首轮 javac 默认 GBK 导致中文源码编码错误；设置 `JAVA_TOOL_OPTIONS=-Dfile.encoding=UTF-8` 后资源编译、aapt2 link、javac 通过；D8 阶段失败：脚本调用无扩展名 `build-tools/36.0.0/d8`，SDK 实际只提供 d8.bat，退出 127；没有 APK |
| GPU/gpu-host | BLOCKED | 检查 `scripts/build-gpu.sh`、`gpu/env.sh` | 依赖仓库外 work/src/reims-vgpu、work/src/metal2vulkan 及 rustup 的 Android target；当前未检出源码且无 cargo/rustc/rustup。未编译 gpu-host |
| app/jni display relay | PASS（独立） | APK 脚本前段调用 NDK Clang，约 1 秒 | 成功产出 `libidroidpanel.so`、`libidroidrelay.so`，已复制到 artifacts/build |

ikernel 的显式 Windows 构建命令：

```powershell
& 'E:\dev\android-sdk\cmake\3.22.1\bin\cmake.exe' -S 'D:\iPhone-18-Fold\iDroid' -B 'D:\iPhone-18-Fold\artifacts\build\ikernel-cmake' -G Ninja '-DCMAKE_MAKE_PROGRAM=E:\dev\android-sdk\cmake\3.22.1\bin\ninja.exe' '-DCMAKE_TOOLCHAIN_FILE=E:\dev\android-sdk\ndk\28.2.13676358\build\cmake\android.toolchain.cmake' -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-33 -DCMAKE_BUILD_TYPE=RelWithDebInfo
& 'E:\dev\android-sdk\cmake\3.22.1\bin\cmake.exe' --build 'D:\iPhone-18-Fold\artifacts\build\ikernel-cmake' --parallel 4
```

APK 构建既依赖 Bash，也假设 d8/apksigner 是无扩展名 Unix 命令；Windows 上须增加 wrapper 或在兼容 Linux SDK 的 WSL 构建环境跑。本轮按“不改源码”边界记录阻塞。Git 状态复核仍是 fold/dev，main clean。

## 补充验证：fwprep Android arm64 构建通过（2026-12-10 12:08 +08:00）
- GOOS=android GOARCH=arm64 CGO_ENABLED=1 CC=E:\dev\android-sdk\ndk\28.2.13676358\toolchains\llvm\prebuilt\windows-x86_64\bin\aarch64-linux-android33-clang.cmd
- 产物：D:\iPhone-18-Fold\artifacts\build\fwprep-android-arm64（11,061,416 bytes），退出码 0（注意：lzfse-cgo 要求 CGO_ENABLED=1，因此直接用 Android NDK Clang 交叉编译通过；纯 Go 包单测可按包在 CGO_ENABLED=0 下执行或在 WSL/Linux 下跑全量单测）。