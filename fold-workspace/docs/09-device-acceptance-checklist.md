# W1-7 小米 18 Fold 真机验收清单（v1）

> 日期：2026-12-10 | 对应主规划：G4 真机门、M2（轨 A 首轮上机）、M3（轨 B iPhone Duo 固件与体验）
> 探针脚本：`D:\iPhone-18-Fold\artifacts\probe\probe.ps1`（Windows）与 `probe.sh`（Linux/WSL）

## 0. 决策门 G4：真机 1 分钟一键体检（上机前置门）

执行命令：
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\iPhone-18-Fold\artifacts\probe\probe.ps1
```

| 验收项 | 判定命令/字段 | 通过阈值 | 失败/告警后的下一步动作 |
|---|---|---|---|
| **G4-1 基础 Armv8.3 指令** | `probe-result.json` -> `CPU_BASE_V83` | `PASS`（`atomics`/`lrcpc`/`jscvt`/`paca`/`pacg` 全齐） | 若缺失，参考 PR #46 启用软模拟或终止移植 |
| **G4-2 `arm64e.x1` 指令位** | `CPU_ARM64EX1`（`cpa`/`cpa2`/`pauth_lr`） | `PASS` 可直跑；`WARN` 为预期（Armv9.3-A） | `WARN` 确认 **W2-3 离线指令重写器必选** |
| **G4-3 SME/SME2 能力** | `CPU_SME2` | `PASS`（预期玄戒 O3 支持） | 决定 `profile.kv` 中 `advertise_sme` 开关 |
| **G4-4 Linux 内核版本** | `KERNEL_VER` | `>= 5.13`（Android 17 预期 6.x） | 低于 5.13 需确认 `PR_PAC_SET_ENABLED_KEYS` 替代方案 |
| **G4-5 RAM 与 `/data` 空间** | `RAM_GE_8GB`、`DISK_GE_50GB` | RAM `>= 8 GB`，`/data` 空闲 `>= 50 GB` | 清理空间，否则 IPSW 解包失败 |
| **G4-6 幻影进程限制** | `PHANTOM_PROC` | `max_phantom_processes >= 256` 或开发者选项已关闭限制 | 执行 `adb shell device_config put activity_manager max_phantom_processes 2147483647` |
| **G4-7 Mali-G2-Ultra-NX Vulkan 扩展** | `VULKAN_EXTS`（待 W1-6 补全 checklist） | 必需扩展全绿（含 `VK_EXT_attachment_feedback_loop_layout`） | 若缺失扩展，先放 `files/no-gpu` 切 CPU 链路过 M2，同时启动 W2-8 补丁 |
| **G4-8 内外屏分辨率与挖孔实测坐标** | `Resolutions`、`Cutouts`、`FoldState` | 采集到外屏 `1168x1712` 与内屏 `1672x2364` 及精确 `DisplayCutout` 像素矩形 | 回填至 `aperture` 灵动岛 Tweak 配置文件与 `v68ap-19,4.json` |

---

## 1. 里程碑 M2：轨 A（`iPhone14,7 / 24B156`）真机首轮验收

| 编号 | 验收项 | 验证方法 | 通过标准 | 失败回退 |
|---|---|---|---|---|
| **M2-1** | G4 探针全绿或已记录降级策略 | 跑 `probe.ps1` | 无 `FAIL` 项 | 按 G4 表逐项修复 |
| **M2-2** | `iPhone14,7` 启动到 SpringBoard 主屏 | 安装 `fold/dev` APK 并拉取 `adb shell run-as dev.idroid.panel cat files/ikernel.log` | 首次启动 < 10 min、后续 < 60 s 进入桌面，无 `backboardd` 崩溃循环 | 放 `files/no-gpu` 隔离 GPU 问题 |
| **M2-3** | `SpringBoard` Tweak 注入生效 | 在 `files/ikernel.args` 配置 `--only SpringBoard --guest-env DYLD_INSERT_LIBRARIES=...`，查 `ikernel.log` | 日志可见 `aperture.dylib` 构造器打印，桌面灵动岛位置/显隐按配置变化 | 若被 `CS_RESTRICT` 拦截，按基线移除 `codesign.cpp` L169 的 `0x800\|0x2000` 后重编 |
| **M2-4** | 外屏 / 内屏手动切换无崩溃 | 在折叠/展开态下触发壳层切换，核对渲染画面与触控落点 | 画面无拉伸变形、无黑屏卡死，四角与边缘返回手势准确 | 保留手动 Respring / 固定单屏模式兜底 |

---

## 2. 里程碑 M3：轨 B（`iPhone Duo / iPhone19,4 / 24B91034`）真机验收

| 编号 | 验收项 | 验证方法 | 通过标准 | 失败回退 |
|---|---|---|---|---|
| **M3-1** | 经重写后的 `24B91034` 固件启动到 SpringBoard | 检查 `ikernel.log` 是否出现 `illegal instruction` (`SIGILL`) | 0 次未处理 `SIGILL`，成功亮桌面 | 对剩余长尾指令启用兜底 C1（`signals.cpp` `SIGILL` 软模拟）或切回兜底 C2（14,7 伪双屏） |
| **M3-2** | 灵动岛双挖孔精准对齐 | 外屏（居中单孔）与内屏（右上角单孔）实拍/截屏叠加检查 | 两屏灵动岛/状态栏均不与真机物理挖孔冲突，展开动画流畅 | 通过 Tweak 配置文件热调坐标偏移（免重编） |
| **M3-3** | 铰链/折叠态热切换稳定性 | 连续执行 **10 次**「合盖外屏 ↔ 展开内屏」切换（含前台打开 App 场景） | 10/10 成功切换、无 `backboardd`/`SpringBoard` 崩溃、无 `gpu-host` 死锁、单次切换耗时 < 1.5 s | 若 GPU 重建卡死，切回双静态 `AImageReader` 方案或退回手动切换 |