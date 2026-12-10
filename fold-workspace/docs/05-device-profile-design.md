# Device Profile 统一画像设计

日期：2026-12-10。设计提案，尚未改源码。配置放在 `iDroid/profiles/<device>.json`，以稳定小写 ID 选择设备，V68AP 未证实的值必须缺省，不能用猜测驱动安装或 patch。

## Schema v1 示例：d27ap-14,7

```json
{
  "schemaVersion": 1,
  "id": "d27ap-14,7",
  "identity": {"product":"iPhone14,7","deviceName":"iPhone 14","board":"D27AP","model":"D27AP","compatible":["D27AP","iPhone14,7","AppleARM"]},
  "firmware": {
    "productVersion":"27.2.1","build":"24B156",
    "ipswUrl":"https://updates.cdn-apple.com/2026FallFCS/c88fcdd7-5c0b-4f57-81f3-42fc081327fc/iPhone14,7_27.2.1_24B156_Restore.ipsw",
    "ipswFileName":"iPhone14,7_27.2.1_24B156_Restore.ipsw","archiveSizeBytes":11435790353,
    "members": {
      "system":{"path":"141-10327-223.dmg.aea","sizeBytes":8388608000,"crc32":null},
      "cryptex":{"path":"141-09773-235.dmg.aea","sizeBytes":2415919104,"crc32":null},
      "deviceTree":{"path":"Firmware/all_flash/DeviceTree.d27ap.im4p","sizeBytes":51588,"crc32":null}
    },
    "dyldCache":{"prefix":"dyld_shared_cache_arm64e","baseName":"dyld_shared_cache_arm64e","relativePath":"/System/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e"},
    "patchSets":[{"id":"quartzcore-24B156","image":"QuartzCore","imageUuid":null,"imageSha256":null,"patches":[{"offset":"0x184301BB4","expected":["0xD503237F"],"replacement":["0x140DBE09"]},{"offset":"0x1846BA540","expected":null,"replacement":["0xD2800000","0xD65F03C0"]}]}]
  },
  "soc":{"chipId":"0x8110","cpuType":"T8110","features":[]},
  "os":{"kernelRelease":"Darwin Kernel Version 27.2.0","kernelBuild":"xnu-13432.42.3~28","kernelDate":"Tue Oct 13 21:26:30 PDT 2026","releaseArch":"ARM64_T8110","osVersion":"24B156"},
  "display":{"panels":[{"id":"primary","deviceTreeNode":"disp0","widthPx":1170,"heightPx":2532,"ppi":460,"touchInsetMm":2}],"primaryPanel":"primary","initialMode":{"widthPx":1170,"heightPx":2532},"services":[{"deviceTreeNode":"disp0","class":"IOMobileFramebufferShim"}]},
  "launchd":{"allow":[],"deny":[]}
}
```

schema 应允许缺省未知字段，并为高风险值增加来源/状态元数据（如 BuildManifest、固件成员清单、`verified|assumed|unknown`）。Patch 必须要求 build、架构、image UUID/hash 与 expected bytes 匹配，否则 fail closed。`v68ap-19,4` 应先建身份骨架，未核验的 member、chip id、面板、patch 留空/unknown。

## 各端读取方式

- **Go/fwprep**：显式 `--profile`，验证 schema、必需成员、文件校验信息；下载器与安装器共用成员表。默认仍为 d27ap。profile 路径可重定位。
- **C++/ikernel**：避免早期启动依赖重型 JSON parser。构建时由同一 JSON 生成只读 header 与 profile digest；sysctl、IOKit、loader 读取不可变结构。未知 profile/build 立即失败。
- **Java/Android**：profile 打进 assets，启动校验并只读加载；下载 URL、成员列表、PanelView 首帧默认比例来自 profile，缓存元数据记录 profile digest。
- **gpu-host**：profile 提供 initial mode，`--mode WxH` 仍有最高优先级；运行时折叠切换需单独扩展 hostlink resize、重建 AImageReader/Surface 并握手，不由静态画像单独解决。
- **一致性**：统一 JSON Schema 校验；生成 Go/C++/Java 消费物并在构建时检查相同 SHA256，消除手抄配置漂移。

## iPhone14,7 回归零破坏门槛

先把当前行为固化为 golden：固件 URL/成员/大小、registry 节点、sysctl 回复、IOKit 面板值、默认 aspect、gpu-host mode、QuartzCore patch bytes/offset。profile 复制当前值且作为无参数默认项；fixture tests 对比迁移前后的每项结果。Patch 测试必须验证 expected bytes；未知固件拒绝 patch。V68AP 缺数据时禁止借用 d27ap patch。分模块只读加载和 diff 后再启用。只有 Wave 2 接入并通过上述回归后，才可称零破坏已验证。
