#!/usr/bin/env python3
"""Compare D27 with a Git baseline, run policy tests, and inspect the delivered APK."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import zipfile
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--base", default="main")
parser.add_argument("--build", type=Path, required=True, help="directory containing the five deliverables")
parser.add_argument("--report", type=Path, required=True)
args = parser.parse_args()
rows = []
logs = []
sha = lambda b: hashlib.sha256(b).hexdigest()


def run(*cmd, cwd=ROOT, env=None):
    result = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.returncode, result.stdout.decode("utf-8", "replace").strip()


def git(*args):
    rc, out = run("git", *args)
    if rc:
        raise ValueError(out)
    return out


def get(path):
    return (ROOT / path).read_text(encoding="utf-8")


def baseline(path):
    return git("show", args.base + ":" + path)


def match(pattern, text):
    hit = re.search(pattern, text)
    if not hit:
        raise ValueError("cannot locate baseline/comparison field: " + pattern)
    return hit.group(1)


def check(label, before, after):
    rows.append((label, before == after, before, after))


def test(label, *cmd, cwd=ROOT, env=None, expected=0):
    code, out = run(*cmd, cwd=cwd, env=env)
    check(label, expected, code)
    logs.append((label, subprocess.list2cmdline(cmd), out))
    return out


profdir = ROOT / "profiles"
profiles = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in profdir.glob("*.json")}
d27 = profiles["d27ap-14,7"]
fw, identity = d27["firmware"], d27["identity"]
panel = d27["display"]["panels"][0]
header = get("kernel/device_profile.generated.h")
app = "app/src/dev/idroid/panel/"
download = baseline(app + "FirmwareDownload.java")
for name, current in (("VERSION",fw["productVersion"]),("BUILD",fw["build"]),("DEVICE",identity["product"]),("DEVICE_NAME",identity["deviceName"])):
    check("Android " + name, match(r'\b'+name+r' = "([^"]+)"', download), current)
url = "".join(re.findall(r'"([^"]+)"', match(r'URL_IPSW\s*=\s*([^;]+);', download)))
check("IPSW URL", url, fw["ipswUrl"])
check("IPSW 文件名", url.rsplit("/",1)[1], fw["ipswFileName"])
check("IPSW 总字节数", int(match(r"IPSW_SIZE = (\d+)L", download)), fw["archiveSizeBytes"])
keys = re.findall(r'"(\w+)"', match(r"String\[\] keys = \{([^}]+)", get(app+"DeviceProfile.java")))
base_roles = match(r"MEMBERS = \{([^}]+)",download).replace(" ","").split(",")
sizes = list(map(int,re.findall(r"\d+",match(r"SIZES = \{([^}]+)",download))))
install = baseline("tools/fwprep/install.go")
for label, role, size in zip(base_roles,keys,sizes,strict=True):
    m = fw["members"][role]
    name = match(r'\b'+label+r'\s*=\s*"([^"]+)"', download)
    check("Android "+label+"（成员，压缩字节数）",[name,size],[m["path"],m["sizeBytes"]])
    var = {"system":"systemImage","cryptex":"cryptexImage","deviceTree":"deviceTree"}[role]
    check("Go "+role, match(r'\b'+var+r'\s*=\s*"([^"]+)"',install),m["path"].rsplit("/",1)[-1])

base_sys = baseline("kernel/bsd_sysctl.cpp")
new_sys = get("kernel/bsd_sysctl.cpp")
for key,var in re.findall(r'\{"([^"]+)",[^\n]+?return str\(profile::(\w+)\)',new_sys):
    before = match(r'\{"'+re.escape(key)+r'",[^\n]+?return str\("([^"]*)"\)',base_sys)
    check("sysctl "+key,before,match(var+r'\[\] = "([^"]*)"',header))
old_sys_entries = dict(re.findall(r'\{"([^"]+)",[^\n]+?return str\("([^"]*)"\)',base_sys))
new_vars = dict(re.findall(r'\{"([^"]+)",[^\n]+?return str\(profile::(\w+)\)',new_sys))
new_strings = dict(re.findall(r'\{"([^"]+)",[^\n]+?return str\("([^"]*)"\)',new_sys))
new_strings.update({k:match(v+r'\[\] = "([^"]*)"',header) for k,v in new_vars.items()})
check("全部字符串 sysctl：键与值",old_sys_entries,new_strings)
base_io = baseline("kernel/iokit.cpp")
for key in ("kPanelWidth","kPanelHeight","kPanelPpi"):
    check("IOKit "+key,int(match(key+r" = (\d+)",base_io)),int(match(key+r" = (\d+)",header)))
check("触控边缘 mm",float(match(r'kRimX = ([\d.]+)f',base_io)),float(match(r'kTouchInsetMm = ([\d.]+)f',header)))
reg = baseline("tools/fwprep/registry.go")
check("IORegistry chip-id",int(match(r'"chip-id":\s*u32\((0x\w+)',reg),16),int(d27["soc"]["chipId"],16))
check("IORegistry 平台",match(r'platform := &regNode\{name: "([^"]+)',reg),identity["board"])
check("IORegistry model",match(r'"model", vData\("([^"\\]+)\\x00',reg),identity["registryModel"])
check("IORegistry compatible",match(r'"compatible", vData\("([^"]+)"',reg).split(r"\x00")[:-1],identity["compatible"])
check("显示服务",list(re.search(r'disp0.children = append\(disp0.children, &regNode\{name: "([^"]+)", class: "([^"]+)"',reg).groups()),
      [d27["display"]["services"][0][k] for k in ("deviceTreeNode","class")])
mode = [int(match(k+r" = (\d+)",header)) for k in ("kModeWidth","kModeHeight")]
gpu = "gpu/host/gpu-host.cpp"
check("GPU 默认模式",list(map(int,re.search(r"mode_width = (\d+), mode_height = (\d+)",baseline(gpu)).groups())),mode)
check("GPU 命令行覆盖解析仍位于默认值和显示启动之间",True,
      get(gpu).index("mode_width = idroid::profile::") < get(gpu).index('sscanf(argv[arg + 1], "%ux%u", &mode_width, &mode_height)') < get(gpu).index("display.start(mode_width, mode_height"))
check("Java 首帧前比例（分子、分母）",list(map(int,re.search(r"DEFAULT_ASPECT = (\d+)f / (\d+)f",baseline(app+"PanelView.java")).groups())),
      [d27["display"]["initialMode"][k] for k in ("widthPx","heightPx")])
base_loader = baseline("kernel/loader.cpp")
check("DSC 基名",match(r'kPrefix\[\] = "([^"]+)"',base_loader),fw["dyldCache"]["baseName"])
check("DSC 虚拟路径",match(r'"(/System/Cryptexes/[^"]+/dyld_shared_cache_arm64e)"',base_loader),fw["dyldCache"]["relativePath"])
def words(s):
    return [[hex(int(x,16)) for x in triplet] for triplet in re.findall(r"\{(0x\w+), (0x\w+), (0x\w+)\}",s)]
check("QuartzCore C++（地址、替换词、原词）",words(base_loader),words(header))
old_cache = baseline("tools/fwprep/cache.go")
site,orig,src,dst = [int(x,16) for x in re.search(r'\{(0x\w+), \[\]uint32\{(0x\w+)\}, \[\]uint32\{branch\((0x\w+), (0x\w+)\)',old_cache).groups()]
patches = fw["patchSets"][0]["patches"]
check("Go QuartzCore 第一处（地址、原词、分支编码）",[hex(site),hex(orig),hex(0x14000000|(((dst-src)//4)&0x3ffffff))],
      [hex(int(x,16)) for x in (patches[0]["offset"],patches[0]["expected"][0],patches[0]["replacement"][0])])
slot,*replacements = re.search(r'\{(0x\w+), nil, \[\]uint32\{(0x\w+), (0x\w+)',old_cache).groups()
check("Go QuartzCore 第二处（地址、替换词）",[slot,*replacements],[patches[1]["offset"],*patches[1]["replacement"]])
check("生成头可重现",header,runpy.run_path("scripts/gen-profile.py")["generate"](d27,profdir/"d27ap-14,7.json"))
check("Go 内嵌清单与全部画像一致",profiles,json.loads(get("tools/fwprep/catalog.generated.json")))
env = dict(os.environ, CGO_ENABLED="0", GOOS="windows" if os.name=="nt" else sys.platform, GOARCH=run("go","env","GOHOSTARCH")[1])
test("Go 画像、补丁预检及本地 ZIP 样本","go","test","-count=1","-v","profile.go","patchguard.go","localipsw.go","profile_test.go",cwd=ROOT/"tools/fwprep",env=env)
test("生成器单测",sys.executable,"scripts/test-gen-profile.py")
out = test("V68 打包门拒绝缺补丁画像",sys.executable,"scripts/check-pack-profile.py","v68ap-19,4",str(args.build/"ikernel-android-arm64"),expected=1)
check("V68 拒绝原因",True,"missing verified patches or display" in out)
apk = args.build/"idroid.apk"
checksums = {apk.name:(apk.stat().st_size,sha(apk.read_bytes()))}
with zipfile.ZipFile(apk) as z:
    check("APK ZIP CRC",None,z.testzip())
    check("APK DEX",b"dex\n",z.read("classes.dex")[:4])
    check("打包选择器","d27ap-14,7",z.read("assets/profiles/active.txt").decode().strip())
    for key in profiles:
        file=profdir/(key+".json")
        check("资产 "+key,sha(file.read_bytes()),sha(z.read("assets/profiles/"+file.name)))
    for name,soname in (("ikernel-android-arm64","libikernel.so"),("fwprep-android-arm64","libfwprep.so"),("libidroidpanel.so","libidroidpanel.so"),("libidroidrelay.so","libidroidrelay.so")):
        data=(args.build/name).read_bytes()
        checksums[name]=(len(data),sha(data))
        check("APK 字节一致 "+name,sha(data),sha(z.read("lib/arm64-v8a/"+soname)))
        check("ELF64 AArch64 架构 "+name, [b"\x7fELF",2,183], [data[:4],data[4],int.from_bytes(data[18:20],"little")])
test("D27 内核画像指纹与资产一致",sys.executable,"scripts/check-pack-profile.py","d27ap-14,7",str(args.build/"ikernel-android-arm64"))
sdk = Path(os.environ["ANDROID_HOME"])/"build-tools"
bt = max((d for d in sdk.iterdir() if re.fullmatch(r"[\d.]+",d.name)),key=lambda d:tuple(map(int,d.name.split("."))))
test("APK 签名","java","-cp",str(bt/"lib/apksigner.jar"),"com.android.apksigner.ApkSignerTool","verify","--verbose",str(apk))
test("APK 对齐",str(bt/("zipalign.exe" if os.name=="nt" else "zipalign")),"-c","4",str(apk))
version = test("APK 版本读取",str(bt/("aapt.exe" if os.name=="nt" else "aapt")),"dump","badging",str(apk))
logs[-1]=(*logs[-1][:2],version.splitlines()[0] if version else "")
tag = git("describe","--always","--tags","--match","v[0-9]*","--dirty").removeprefix("v")
check("APK 对应当前源码版本",tag,match(r"versionName='([^']+)'",version))
check("APK 版本号",git("rev-list","--count","HEAD"),match(r"versionCode='(\d+)'",version))
def cell(x):
    if isinstance(x,(list,dict)) or len(str(x))>250:
        x=repr(x) if isinstance(x,list) else json.dumps(x,ensure_ascii=False,sort_keys=True) if isinstance(x,dict) else x
    x=str(x)
    return ("sha256:"+sha(x.encode()) if len(x)>800 else x.replace("|",r"\|").replace("\n",r"\n"))
failed=sum(not ok for _,ok,_,_ in rows)
text=[ "# W2-1 · D27 默认画像离线回归", "",
       f"{datetime.now().astimezone():%Y-%m-%d %H:%M %Z}。{len(rows)-failed}/{len(rows)} 项通过。基线 {args.base}：{git('rev-parse',args.base)}；候选：{git('branch','--show-current')} / {git('rev-parse','HEAD')}。",
       "", "对照来源：git show 读取基线源码；候选读取生成头、画像和实际 APK。合成缓存与 ZIP 测试运行生产 Go 校验逻辑，未读取真实 IPSW。第二处补丁以前不检查原词，现在用基线 loader 的还原表验证。", "",
       "| 校验 | 结果 | 基线 / 期望 | 候选 / 实际 |","|---|---|---|---|"]
text += [f"| {k} | {'PASS' if ok else 'FAIL'} | {cell(a)} | {cell(b)} |" for k,ok,a,b in rows]
text += ["","## 交付产物","","| 文件 | 字节 | SHA-256 |","|---|---:|---|"]+[f"| {n} | {l} | {h} |" for n,(l,h) in checksums.items()]
text += ["","## 构建和复验","","Windows；编译目标 Android arm64。依次生成画像、用 Android NDK 的 CMake 工具链编译 ikernel、复制到 build/android/ikernel、从 Git Bash 运行 scripts/build-apk.sh；将五件产物复制到 artifacts/build。APK 使用本地开发签名。","",
         "重新生成：python scripts/gen-profile.py profiles/d27ap-14,7.json --catalog tools/fwprep/catalog.generated.json",
         "复验：python scripts/profile-regression.py --base main --build ../artifacts/build --report ../docs/10-profile-regression.md",
         "", "## 实跑输出",""]
for name,cmd,out in logs:
    text += [name, "", "~~~text",cmd,out,"~~~",""]
text += ["## 范围与限制","", "CPU 渲染版，未打包可选 GPU、guest-audio、guest-installer。gpu-host 的默认值和命令行优先级只做了源码对比。Windows 原生运行可移植 Go 子集；完整 fwprep 为 Android 交叉构建。未启动客体或执行真机安装，不能据此证明首次开机、显示、GPU 和折叠行为。V68 的 CPID 据 06-ipsw-intel.md §3.1；显示参数、注册表 model/compatible、QuartzCore 原词和地址未证实。禁止用 D27 参数代填。"]
args.report.write_text("\n".join(text)+"\n",encoding="utf-8",newline="\n")
for k,ok,a,b in rows:
    if not ok: print("FAIL",k,cell(a),cell(b))
print(f"{len(rows)-failed}/{len(rows)} checks passed: {args.report}")
sys.exit(bool(failed))
