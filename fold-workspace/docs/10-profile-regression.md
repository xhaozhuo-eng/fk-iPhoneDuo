# W2-1 · D27 默认画像离线回归

2026-12-10 12:41 中国标准时间。67/67 项通过。基线 main：aae91ced6c1ca934e84fab50df2b6d8085d6e25a；候选：fold/dev / 7cb07296f2bb68a3198be51f5116ef6f5ac40a96。

对照来源：git show 读取基线源码；候选读取生成头、画像和实际 APK。合成缓存与 ZIP 测试运行生产 Go 校验逻辑，未读取真实 IPSW。第二处补丁以前不检查原词，现在用基线 loader 的还原表验证。

| 校验 | 结果 | 基线 / 期望 | 候选 / 实际 |
|---|---|---|---|
| Android VERSION | PASS | 27.2.1 | 27.2.1 |
| Android BUILD | PASS | 24B156 | 24B156 |
| Android DEVICE | PASS | iPhone14,7 | iPhone14,7 |
| Android DEVICE_NAME | PASS | iPhone 14 | iPhone 14 |
| IPSW URL | PASS | https://updates.cdn-apple.com/2026FallFCS/c88fcdd7-5c0b-4f57-81f3-42fc081327fc/iPhone14,7_27.2.1_24B156_Restore.ipsw | https://updates.cdn-apple.com/2026FallFCS/c88fcdd7-5c0b-4f57-81f3-42fc081327fc/iPhone14,7_27.2.1_24B156_Restore.ipsw |
| IPSW 文件名 | PASS | iPhone14,7_27.2.1_24B156_Restore.ipsw | iPhone14,7_27.2.1_24B156_Restore.ipsw |
| IPSW 总字节数 | PASS | 11435790353 | 11435790353 |
| Android DEVICE_TREE（成员，压缩字节数） | PASS | ['Firmware/all_flash/DeviceTree.d27ap.im4p', 51588] | ['Firmware/all_flash/DeviceTree.d27ap.im4p', 51588] |
| Go deviceTree | PASS | DeviceTree.d27ap.im4p | DeviceTree.d27ap.im4p |
| Android CRYPTEX（成员，压缩字节数） | PASS | ['141-09773-235.dmg.aea', 2415919104] | ['141-09773-235.dmg.aea', 2415919104] |
| Go cryptex | PASS | 141-09773-235.dmg.aea | 141-09773-235.dmg.aea |
| Android SYSTEM（成员，压缩字节数） | PASS | ['141-10327-223.dmg.aea', 8388608000] | ['141-10327-223.dmg.aea', 8388608000] |
| Go system | PASS | 141-10327-223.dmg.aea | 141-10327-223.dmg.aea |
| sysctl kern.osrelease | PASS | 27.2.0 | 27.2.0 |
| sysctl kern.version | PASS | Darwin Kernel Version 27.2.0: Tue Oct 13 21:26:30 PDT 2026; root:xnu-13432.42.3~28/RELEASE_ARM64_T8110 | Darwin Kernel Version 27.2.0: Tue Oct 13 21:26:30 PDT 2026; root:xnu-13432.42.3~28/RELEASE_ARM64_T8110 |
| sysctl kern.osversion | PASS | 24B156 | 24B156 |
| sysctl kern.osproductversion | PASS | 27.2.1 | 27.2.1 |
| sysctl kern.osproductversioncompat | PASS | 27.2.1 | 27.2.1 |
| sysctl hw.target | PASS | D27AP | D27AP |
| sysctl hw.jetsam_properties_product_type | PASS | D27 | D27 |
| sysctl hw.machine | PASS | iPhone14,7 | iPhone14,7 |
| sysctl hw.model | PASS | D27AP | D27AP |
| sysctl hw.targettype | PASS | D27 | D27 |
| sysctl hw.product | PASS | iPhone14,7 | iPhone14,7 |
| 全部字符串 sysctl：键与值 | PASS | sha256:27b22ff4e11f36e4d454c6436d7a14bdd8eb2c3b5e5238a5e717898a678427d5 | sha256:27b22ff4e11f36e4d454c6436d7a14bdd8eb2c3b5e5238a5e717898a678427d5 |
| IOKit kPanelWidth | PASS | 1170 | 1170 |
| IOKit kPanelHeight | PASS | 2532 | 2532 |
| IOKit kPanelPpi | PASS | 460 | 460 |
| 触控边缘 mm | PASS | 2.0 | 2.0 |
| IORegistry chip-id | PASS | 33040 | 33040 |
| IORegistry 平台 | PASS | D27AP | D27AP |
| IORegistry model | PASS | iPhone14,7 | iPhone14,7 |
| IORegistry compatible | PASS | ['D27AP', 'iPhone14,7', 'AppleARM'] | ['D27AP', 'iPhone14,7', 'AppleARM'] |
| 显示服务 | PASS | ['disp0', 'IOMobileFramebufferShim'] | ['disp0', 'IOMobileFramebufferShim'] |
| GPU 默认模式 | PASS | [1170, 2532] | [1170, 2532] |
| GPU 命令行覆盖解析仍位于默认值和显示启动之间 | PASS | True | True |
| Java 首帧前比例（分子、分母） | PASS | [1170, 2532] | [1170, 2532] |
| DSC 基名 | PASS | dyld_shared_cache_arm64e | dyld_shared_cache_arm64e |
| DSC 虚拟路径 | PASS | /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e | /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e |
| QuartzCore C++（地址、替换词、原词） | PASS | [['0x184301bb4', '0x140dbe09', '0xd503237f'], ['0x1846ba540', '0xd2800000', '0xd503237f'], ['0x1846ba544', '0xd65f03c0', '0xa9be4ff4']] | [['0x184301bb4', '0x140dbe09', '0xd503237f'], ['0x1846ba540', '0xd2800000', '0xd503237f'], ['0x1846ba544', '0xd65f03c0', '0xa9be4ff4']] |
| Go QuartzCore 第一处（地址、原词、分支编码） | PASS | ['0x184301bb4', '0xd503237f', '0x140dbe09'] | ['0x184301bb4', '0xd503237f', '0x140dbe09'] |
| Go QuartzCore 第二处（地址、替换词） | PASS | ['0x1846BA540', '0xD2800000', '0xD65F03C0'] | ['0x1846BA540', '0xD2800000', '0xD65F03C0'] |
| 生成头可重现 | PASS | sha256:e618588f85c6d1d68ea9512302eb999a0561c6568b0465c8faf57e0a2884efd9 | sha256:e618588f85c6d1d68ea9512302eb999a0561c6568b0465c8faf57e0a2884efd9 |
| Go 内嵌清单与全部画像一致 | PASS | sha256:7c3069086e44b662cb1bd4fc3c10e9577353e22f38e8d55738a52cbfdfb7d0e2 | sha256:7c3069086e44b662cb1bd4fc3c10e9577353e22f38e8d55738a52cbfdfb7d0e2 |
| Go 画像、补丁预检及本地 ZIP 样本 | PASS | 0 | 0 |
| 生成器单测 | PASS | 0 | 0 |
| V68 打包门拒绝缺补丁画像 | PASS | 1 | 1 |
| V68 拒绝原因 | PASS | True | True |
| APK ZIP CRC | PASS | None | None |
| APK DEX | PASS | b'dex\n' | b'dex\n' |
| 打包选择器 | PASS | d27ap-14,7 | d27ap-14,7 |
| 资产 d27ap-14,7 | PASS | d35fea6a4fc1deec5e5674b21e8a83e3e693549cf1d98c80def1b8ca85f150d3 | d35fea6a4fc1deec5e5674b21e8a83e3e693549cf1d98c80def1b8ca85f150d3 |
| 资产 v68ap-19,4 | PASS | 0c675bebee47904ba611f90008a8c2c675778409c8ccdf6c8fe455c3b970dcbe | 0c675bebee47904ba611f90008a8c2c675778409c8ccdf6c8fe455c3b970dcbe |
| APK 字节一致 ikernel-android-arm64 | PASS | 740eeb446bf83626cde29ffdcead28a0756303bec07c00a5135e6c8a35abe558 | 740eeb446bf83626cde29ffdcead28a0756303bec07c00a5135e6c8a35abe558 |
| ELF64 AArch64 架构 ikernel-android-arm64 | PASS | [b'\x7fELF', 2, 183] | [b'\x7fELF', 2, 183] |
| APK 字节一致 fwprep-android-arm64 | PASS | de9ab60b9c66ca35c8860404403de14d9cfe4e4a98ebbd74aa3dfb669e03474b | de9ab60b9c66ca35c8860404403de14d9cfe4e4a98ebbd74aa3dfb669e03474b |
| ELF64 AArch64 架构 fwprep-android-arm64 | PASS | [b'\x7fELF', 2, 183] | [b'\x7fELF', 2, 183] |
| APK 字节一致 libidroidpanel.so | PASS | b859046d6813240521cb1f5849b67df6c2c1640bc9717bd61d0c4a41362b205f | b859046d6813240521cb1f5849b67df6c2c1640bc9717bd61d0c4a41362b205f |
| ELF64 AArch64 架构 libidroidpanel.so | PASS | [b'\x7fELF', 2, 183] | [b'\x7fELF', 2, 183] |
| APK 字节一致 libidroidrelay.so | PASS | e6bae435ab9f9e0dc0ddf9703756741955049a6138bdc52930e962112d71be1c | e6bae435ab9f9e0dc0ddf9703756741955049a6138bdc52930e962112d71be1c |
| ELF64 AArch64 架构 libidroidrelay.so | PASS | [b'\x7fELF', 2, 183] | [b'\x7fELF', 2, 183] |
| D27 内核画像指纹与资产一致 | PASS | 0 | 0 |
| APK 签名 | PASS | 0 | 0 |
| APK 对齐 | PASS | 0 | 0 |
| APK 版本读取 | PASS | 0 | 0 |
| APK 对应当前源码版本 | PASS | 0.2-6-g7cb0729 | 0.2-6-g7cb0729 |
| APK 版本号 | PASS | 69 | 69 |

## 交付产物

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| idroid.apk | 6018479 | c1c894496310465a125970cfbe7b44eea40bf0b6bb42c304cbfcf5a808e5507b |
| ikernel-android-arm64 | 9064880 | 740eeb446bf83626cde29ffdcead28a0756303bec07c00a5135e6c8a35abe558 |
| fwprep-android-arm64 | 7948512 | de9ab60b9c66ca35c8860404403de14d9cfe4e4a98ebbd74aa3dfb669e03474b |
| libidroidpanel.so | 17752 | b859046d6813240521cb1f5849b67df6c2c1640bc9717bd61d0c4a41362b205f |
| libidroidrelay.so | 8320 | e6bae435ab9f9e0dc0ddf9703756741955049a6138bdc52930e962112d71be1c |

## 构建和复验

Windows；编译目标 Android arm64。依次生成画像、用 Android NDK 的 CMake 工具链编译 ikernel、复制到 build/android/ikernel、从 Git Bash 运行 scripts/build-apk.sh；将五件产物复制到 artifacts/build。APK 使用本地开发签名。

重新生成：python scripts/gen-profile.py profiles/d27ap-14,7.json --catalog tools/fwprep/catalog.generated.json
复验：python scripts/profile-regression.py --base main --build ../artifacts/build --report ../docs/10-profile-regression.md

## 实跑输出

Go 画像、补丁预检及本地 ZIP 样本

~~~text
go test -count=1 -v profile.go patchguard.go localipsw.go profile_test.go
=== RUN   TestDefaultProfileIsD27AndHasFirmwareMembers
--- PASS: TestDefaultProfileIsD27AndHasFirmwareMembers (0.00s)
=== RUN   TestV68ProfileHasX1CacheAndNoPatches
--- PASS: TestV68ProfileHasX1CacheAndNoPatches (0.00s)
=== RUN   TestCacheNameMatchesArm64eX1AndSubcache
--- PASS: TestCacheNameMatchesArm64eX1AndSubcache (0.00s)
=== RUN   TestPatchPolicy
--- PASS: TestPatchPolicy (0.00s)
=== RUN   TestActualSystemBuild
--- PASS: TestActualSystemBuild (0.00s)
=== RUN   TestCachePreflight
=== RUN   TestCachePreflight/original
=== RUN   TestCachePreflight/already-patched
=== RUN   TestCachePreflight/unexpected-word
=== RUN   TestCachePreflight/different-image
=== RUN   TestCachePreflight/missing-mapping
=== RUN   TestCachePreflight/truncated
--- PASS: TestCachePreflight (0.01s)
    --- PASS: TestCachePreflight/original (0.00s)
    --- PASS: TestCachePreflight/already-patched (0.00s)
    --- PASS: TestCachePreflight/unexpected-word (0.00s)
    --- PASS: TestCachePreflight/different-image (0.00s)
    --- PASS: TestCachePreflight/missing-mapping (0.00s)
    --- PASS: TestCachePreflight/truncated (0.00s)
=== RUN   TestLocalArchive
=== RUN   TestLocalArchive/valid
=== RUN   TestLocalArchive/duplicate
=== RUN   TestLocalArchive/missing
=== RUN   TestLocalArchive/wrong-size
=== RUN   TestLocalArchive/wrong-archive-size
=== RUN   TestLocalArchive/compressed-image
--- PASS: TestLocalArchive (0.01s)
    --- PASS: TestLocalArchive/valid (0.00s)
    --- PASS: TestLocalArchive/duplicate (0.00s)
    --- PASS: TestLocalArchive/missing (0.00s)
    --- PASS: TestLocalArchive/wrong-size (0.00s)
    --- PASS: TestLocalArchive/wrong-archive-size (0.00s)
    --- PASS: TestLocalArchive/compressed-image (0.00s)
PASS
ok  	command-line-arguments	0.064s
~~~

生成器单测

~~~text
C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe scripts/test-gen-profile.py
...
----------------------------------------------------------------------
Ran 3 tests in 0.006s

OK
~~~

V68 打包门拒绝缺补丁画像

~~~text
C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe scripts/check-pack-profile.py v68ap-19,4 ..\artifacts\build\ikernel-android-arm64
profile is not bootable: missing verified patches or display
~~~

D27 内核画像指纹与资产一致

~~~text
C:\Users\Admin\AppData\Local\Programs\Python\Python312\python.exe scripts/check-pack-profile.py d27ap-14,7 ..\artifacts\build\ikernel-android-arm64

~~~

APK 签名

~~~text
java -cp E:\dev\android-sdk\build-tools\36.0.0\lib\apksigner.jar com.android.apksigner.ApkSignerTool verify --verbose ..\artifacts\build\idroid.apk
Picked up JAVA_TOOL_OPTIONS: -Dfile.encoding=UTF-8
Verifies
Verified using v1 scheme (JAR signing): false
Verified using v2 scheme (APK Signature Scheme v2): true
Verified using v3 scheme (APK Signature Scheme v3): true
Verified using v3.1 scheme (APK Signature Scheme v3.1): false
Verified using v4 scheme (APK Signature Scheme v4): false
Verified for SourceStamp: false
Number of signers: 1
~~~

APK 对齐

~~~text
E:\dev\android-sdk\build-tools\36.0.0\zipalign.exe -c 4 ..\artifacts\build\idroid.apk

~~~

APK 版本读取

~~~text
E:\dev\android-sdk\build-tools\36.0.0\aapt.exe dump badging ..\artifacts\build\idroid.apk
package: name='dev.idroid.panel' versionCode='69' versionName='0.2-6-g7cb0729' platformBuildVersionName='16' platformBuildVersionCode='36' compileSdkVersion='36' compileSdkVersionCodename='16'
~~~

## 范围与限制

CPU 渲染版，未打包可选 GPU、guest-audio、guest-installer。gpu-host 的默认值和命令行优先级只做了源码对比。Windows 原生运行可移植 Go 子集；完整 fwprep 为 Android 交叉构建。未启动客体或执行真机安装，不能据此证明首次开机、显示、GPU 和折叠行为。V68 的 CPID 据 06-ipsw-intel.md §3.1；显示参数、注册表 model/compatible、QuartzCore 原词和地址未证实。禁止用 D27 参数代填。
