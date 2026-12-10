# Android APK 的手机写入清单

阶段 2C 在 Mac 上静态核对 D27AP 包、Android 启动入口、随包原生程序和客体文件系统实现。**当前 APK 的正常启动需要写手机文件。** 下列替代方案供项目经理裁决，尚未实施。没有安装 APK 或采集真机写入轨迹。

表中 `F` 为 Android 应用私有目录 `/data/user/<用户号>/dev.idroid.panel/files`，`R` 为 `F/root`。客体看到的 `/System`、`/private/var` 等都在这棵应用数据树下。动态生成的 UUID、临时名和客体自行选择的文件名以目录范围表示。

| 路径或范围 | 触发时机与操作 | 内存或 Mac 侧方案 |
|---|---|---|
| 应用安装目录、私有数据目录、代码缓存、包管理数据库 | 安装、更新、首次运行时 Android 放置 APK、原生库并管理应用和编译缓存。实际系统路径依用户、安装批次和 Android 版本而变 | Mac 离线验证可以省去安装。应用自身无法禁止系统管理写入 |
| `shared_prefs/setup.xml`、`shared_prefs/update.xml`（相对应用数据目录） | 完成引导、确认后台设置、推迟或跳过版本提示时保存选项；系统可能创建备份文件 | 可改进程内选项，重启后重新选择 |
| `F/firmware/<成员>`、同名 `.part` | 引导下载、续传、解压、校验、取消或清理时创建目录、追加、重写、改名或删除 | Mac 可准备完整输入；把结果复制到手机仍产生写入 |
| `F/root.new/**`、`R/**`、`F/fwprep.log`、`F/fwprep-scratch/**` | 准备固件时解包系统和数据、生成设备画像与缓存；预处理客体应用时建临时目录并清理。成功后删除旧根并改名发布新根 | Mac 可完成准备。手机只读消费还需已有只读数据源和客体运行期覆盖层 |
| `F/ikernel.log` | 实际启动客体内核时创建或截断，子进程标准输出与错误持续追加 | 可改管道接内存环形缓冲，由 Mac 采集 |
| `R/private/var/idroid/`、`home-ready` | 面板开始观察时创建目录；新启动删除旧标记。客体安装服务就绪时创建标记（取决于客体提供该服务） | 可改启动握手消息 |
| `R/private/var/Managed Preferences/mobile/.GlobalPreferences.plist[.new]` | 启动时缺少 CAEnableDeepFramebuffer 设置则建目录、写临时 plist、设权限并改名 | 可在 Mac 准备客体数据卷时生成 |
| `R/Library/Audio/Plug-Ins/HAL/iDroidAudio.driver/**`、`R/usr/libexec/**`、`R/System/Library/xpc/launchd.plist`、`F/fwprep-job.log` | 有对应 APK 资产时复制差异文件、改名并设权限；安装器任务缺失时运行 fwprep 修改启动任务。核对阶段 2A APK，只发现 GPU bundle，未发现 audio 或 installer 资产 | 可在 Mac 装入客体根并生成启动任务 |
| `F/gpu/`、`F/gpu/tmp/**`、`F/gpu/.cache/**` | GPU 启动及能力探测创建目录，设 HOME/TMPDIR；后续渲染和着色器编译可写临时文件及设备相关缓存。驱动私有缓存位置依实现而异 | 临时对象可改匿名内存；跨启动流水线缓存可放弃或通过 Mac 保存，复用需匹配 GPU/驱动 |
| `F/gpu-host.log`、`F/gpu-probe.log` | 启动和探测分别删除旧日志，创建或截断日志并写入；启动逻辑会读日志判断就绪，GpuWatch 也会读取 | 可通过进程管道同时提供就绪、错误和 Mac 端诊断 |
| `R/System/Library/Extensions/reims-graphics.bundle/**` 和对应 `.new` | 启动硬件渲染时比对 APK 资产，缺失或内容不同时创建目录、写临时文件并替换。包括可执行文件、Info.plist、签名资源和协议版本文件 | Mac 可预置同版 bundle，消费端还需避免运行时修补 |
| `F/.ikernel-shm/**`（含 mem-* 等） | 客体进程创建共享内存、信号量、IOSurface 等时建立、扩展、映射与回收共享文件；显式 scratch 参数可改变父目录 | 可设计跨进程匿名共享句柄；需要保留重连和对象生命周期语义 |
| `R/**`，尤其 `R/private/var/**`、应用容器、数据库、偏好和 CrashReporter | 客体文件系统调用按运行负载创建、改写、截断、重命名、删除，修改权限、时间及 user.idroid.* 扩展属性；共享可写映射也可落盘。自定义 ikernel.run 等会改变负载 | 可设计只读基底加内存写时复制；Mac 静态生成无法覆盖实际运行期变化 |
| `R/private/var/mobile/Media/iDroidInbox/**`、`.wake`、客体应用及数据容器、LaunchServices 数据库 | 导入 IPA 时解压至 .part 目录并改名，失败清理；安装服务若可用，会建 FIFO、设置权限、移入容器、替换旧 app、刷新注册数据库并清理收件箱。写 FIFO 的载荷在内核，创建 FIFO 节点会落盘 | Mac 可预处理 IPA；运行期安装仍需可写覆盖层或停用此入口 |
| 应用数据目录下 `cache/logs/idroid-logs-*.zip` | 点分享日志时建目录、删除旧包并生成新 ZIP | 可流式分享或在 Mac 打包 |
| Android 通知、剪贴板、诊断及系统服务管理的状态 | 下载服务创建通知渠道，引导复制指令时写系统剪贴板，运行日志交给 Android 日志服务。系统选择是否持久化，APK 无法静态列举各厂商路径 | Mac 可承接应用诊断；系统侧行为需单独评估 |

**只读兼容项。** Gpu.java 第 48 行对 `F/no-gpu` 只做存在性检查，GpuWatch 的降级与重置只更新进程内状态。`F/ikernel.args`、`F/ikernel.run` 和 `F/gpu-host.args` 也是读取入口，其内容可改变运行时路径。折叠消息、抽象 Unix socket 和 ImageReader 缓冲本身均无需创建文件节点。

可核查的源码入口为 app/src/dev/idroid/panel 下的 Kernel、Gpu、GuestFiles、FirmwareDownload、FirmwareInstall、HomeReady、Installer、Setup、UpdateCheck、DownloadService、LogShare，以及 tools/fwprep、guest/installer/idroid-installd.m 和 kernel 下的 path、bsd_fs、darwin、memobj、iosurface。包内分支与系统管理行为已分别标注。封闭源 GPU 驱动、Android 服务和客体程序的实际逐文件轨迹未知。
