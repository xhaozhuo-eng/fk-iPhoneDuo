# 24B91034 共享缓存指令普查

iPhone19,4 系统共享缓存的 **18 个含重定位信息的映射全部使用 Slide Info v5**。使用 `ipsw dyld info` 检查后，逐个读取 mappingWithSlide 表指定的非空 slide 数据块首个 uint32，18 个值都为 5。主缓存 UUID 为 `FC6D6D51-3913-3C87-9F9D-AFF2AFE3E936`。

## 输入与范围

从 Apple 官方 IPSW 精确读取字节 562605596 至 2978524699，HTTP 206，成员长度 2,415,919,104 字节。用 ipsw fw aea 解密，在 Mac 只读挂载并复制系统缓存目录下 82 个文件。普查覆盖主缓存与 79 个子缓存的全部可执行映射，共 1,147,375,616 个对齐的 32 位字。符号和 atlas 辅助文件不计入扫描，DriverKit 的独立缓存与内核也不在本次输入中。

## 符号位置

QuartzCore 两项为私有函数入口。SpringBoard 系列为 Objective-C 类对象地址。映像偏移从该映像的 __TEXT 起点计算。最后一列从对应子缓存文件开头计算。实际加载地址随 ASLR 变化。运行行为待验证。

| 映像 | 符号 | 未滑动虚拟地址 | 映像偏移 | 子缓存与文件偏移 |
|---|---|---|---|---|
| QuartzCore | CA::WindowServer::AccelServer::renderer() | 0x18428d57c | 0x2d57c | .01 + 0x3e8d57c |
| QuartzCore | CAMetalContextCreate | 0x18463bc0c | 0x3dbc0c | .01 + 0x423bc0c |
| SpringBoard | SBSystemApertureContainerView | 0x2770d9c88 | 0x521ecc88 | .54.dylddata + 0xcfc1c88 |
| SpringBoard | SBSystemApertureController | 0x2770d9c60 | 0x521ecc60 | .54.dylddata + 0xcfc1c60 |
| SpringBoard | SBSystemApertureViewController | 0x2770d9698 | 0x521ec698 | .54.dylddata + 0xcfc1698 |
| SpringBoardFoundation | SBSystemApertureDefaults | 0x1ef998788 | 0x345c3788 | .25.dylddata + 0xd8b4788 |


## 指令统计与复核

GNU binutils 的编码表把标量 addpt、subpt、maddpt、msubpt 归入 CPA。它们各命中 4,745,404、3,095、4,565、1,741 次。四类均在实际输入中取样并经 LLVM 解码确认。仅凭这些编码无法单独判定 CPA2 专属行为，CPA2 专属频次未知。

| 编码族 | 掩码候选 |
|---|---:|
| CPA | 4,754,805 |
| CPA_SVE | 17,186 |
| PAUTH_LR | 21,248,191 |
| SME | 816,676 |
| SME2 | 308,923 |
| shared SVE/SME | 90,829 |
| shared SVE/SME2 | 487,940 |

扫描使用 1,054 条编码规则，同族重叠位置由固定比特最多的规则优先计一次。不同族可以重叠。可执行映射还包含头、常量、填充和字符串，因此表中数字不能直接用作动态频率或实际指令条数。

每个命中助记符在其所属族中取首个样本，将原始字放入本地测试对象的代码段。使用 `xcrun llvm-objdump -d --mattr=+cpa,+pauth-lr,+sme,+sme2` 复核 353 个样本。其中 178 个助记符一致，0 个解码为其他助记符，175 个无法解码。抽样未验证原位置的控制流可达性。合成映射测试验证了 CPA、PAuth_LR、SME 开关、别名去重与普通 NOP 对照。

| 样本字 | LLVM 解码 |
|---|---|
| 0x9a083679 | addpt |
| 0x9b643000 | maddpt |
| 0xdac1a7fe | pacibsppc |
| 0xd65f0bff | 未知 |
| 0x818cc448 | 未知 |
| 0xd503437f | smstart |
| 0xd503427f | smstop |

## 兼容性判定

G2 暂未通过验收。静态扫描没有证明 O3 不支持的指令中至少 99% 可一对一等价重写，也没有测定不可重写长尾是否少于 50 种。G3 保留 docs/13 的有条件结论。本次输入没有新增硬件依赖的运行证据。

复现时使用对应版本的编码表和 24B91034 系统缓存目录，运行 `uv run fw/isa_census.py CACHE_DIR --opcode-table aarch64-tbl.h`。JSON 含编码表 SHA-256、各子缓存扫描量、逐助记符候选数、复核样本和更多类符号。[编码表](https://github.com/RTEMS/sourceware-mirror-binutils-gdb/blob/16c761533854064e088426d987c00e337132439e/opcodes/aarch64-tbl.h) · [测量明细](../artifacts/isa-census/report-19,4.json)
