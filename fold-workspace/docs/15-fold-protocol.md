# Android 折叠显示协议 v1

Android 使用标准铰链角传感器。角度按整度上报，打开至 30° 选择内屏，闭合至 15° 选择外屏，中间保留当前屏。阈值属于轨 A 的软件策略。设置页可选择跟随铰链、外屏或内屏。手动选屏保存在应用进程内。无传感器且未手动选择时，客体使用原画像。

## 消息格式

Android 向面板的 TCP 回环连接发送 20 字节小端记录。五个 uint32 依次为 ASCII 魔数 IDFL、版本 1、面板编号（0 外屏、1 内屏）、铰链角（0 至 180 度）、保留字 0。无效字段丢弃整条记录。首次连接与重连均重发最近一次状态。同一面板的角度变化只更新输入，GPU 端仅在面板变化时切换窗口。APK 和内核使用配套版本，旧内核会关闭收到未知魔数的连接。

IOKit 的尺寸、点密度、物理尺寸与触控边缘使用同一面板快照。外屏为 1398 × 2034、460 ppi，内屏物理参数为 1878 × 2670、430 ppi，客体以横向 2670 × 1878 渲染。目标手机启动时从当前显示模式选择面板，IOKit 在首次查询前初始化进程共享的选择。CPU 帧始终按收到的实际尺寸等比居中。运行中切换后可用 iDroidPanel 的 guest frame 日志确认新尺寸。模拟铰链在专用 IOHIDEventDriver 服务上发布厂商自定义事件，usage page 为 0xff00，usage 为 1。载荷为面板编号和角度两个 uint32。该格式供移植项目使用，SpringBoard 实际消费情况待真机只读联调核实。

GPU 直显链路复用 IDFL 的版本和面板字段，角度和保留字为零。应用在本地 seqpacket 连接建立时重发面板。gpu-host 为各尺寸按需创建并复用 ImageReader，在帧边界更换 Vulkan presenter。旧 reader 保留到进程结束，以便归还未释放的帧。

## Mac 离线复验

从仓库根目录执行以下命令。测试连接临时回环端口，覆盖闭合、展开、重连、协议边界和 GPU 两级回退。

```sh
out=fold-workspace/artifacts/build/fold-test
mkdir -p "$out"
javac -d "$out" app/src/dev/idroid/panel/{PanelLink,GpuWatch,FoldGeometry}.java scripts/tests/FoldProtocolTest.java
java -cp "$out" dev.idroid.panel.FoldProtocolTest
c++ -std=c++17 scripts/tests/fold-panel-test.cpp -o "$out/fold-panel-test"
"$out/fold-panel-test"
```
