import json
from pathlib import Path
from collections import defaultdict

dt_dir = Path(r"D:\iPhone-18-Fold\artifacts\devicetree")
v68 = json.loads((dt_dir / "v68ap.json").read_text(encoding="utf-8"))
d27 = json.loads((dt_dir / "d27ap.json").read_text(encoding="utf-8"))

def walk(node_name, node_dict, path=""):
    cur = f"{path}/{node_name}" if path else f"/{node_name}"
    props = {k: v for k, v in node_dict.items() if k != "children"}
    children_list = node_dict.get("children", [])
    child_names = []
    for ch in children_list:
        if isinstance(ch, dict):
            for ck in ch.keys():
                child_names.append(ck)
    yield cur, props, child_names
    # handle duplicate sibling names by indexing if needed
    seen = defaultdict(int)
    for ch in children_list:
        if isinstance(ch, dict):
            for ck, cv in ch.items():
                idx = seen[ck]
                seen[ck] += 1
                cname = ck if idx == 0 else f"{ck}#{idx}"
                yield from walk(cname, cv, cur)

v68_nodes = {p: (props, ch) for p, props, ch in walk("device-tree", v68["device-tree"])}
d27_nodes = {p: (props, ch) for p, props, ch in walk("device-tree", d27["device-tree"])}

only_v68 = sorted(set(v68_nodes.keys()) - set(d27_nodes.keys()))
only_d27 = sorted(set(d27_nodes.keys()) - set(v68_nodes.keys()))
common = sorted(set(v68_nodes.keys()) & set(d27_nodes.keys()))

print(f"V68AP total nodes: {len(v68_nodes)}")
print(f"D27AP total nodes: {len(d27_nodes)}")
print(f"Common: {len(common)} | Only V68AP: {len(only_v68)} | Only D27AP: {len(only_d27)}")

def show_node(nodes, path, label=""):
    if path not in nodes:
        print(f"  [MISSING] {path}")
        return
    props, ch = nodes[path]
    print(f"--- {label} {path} (children={len(ch)}: {ch[:20]}) ---")
    for k, v in sorted(props.items()):
        s = repr(v)
        if len(s) > 160:
            s = s[:160] + "...(trunc)"
        print(f"  {k}: {s}")

print("\n================ ROOT ================")
show_node(v68_nodes, "/device-tree", "V68AP")
show_node(d27_nodes, "/device-tree", "D27AP")

print("\n================ CHOSEN ================")
show_node(v68_nodes, "/device-tree/chosen", "V68AP")
show_node(d27_nodes, "/device-tree/chosen", "D27AP")

print("\n================ PRODUCT ================")
show_node(v68_nodes, "/device-tree/product", "V68AP")
show_node(d27_nodes, "/device-tree/product", "D27AP")

print("\n================ CPUS ================")
for p in sorted(v68_nodes.keys()):
    if p.startswith("/device-tree/cpus"):
        show_node(v68_nodes, p, "V68AP")
for p in sorted(d27_nodes.keys()):
    if p.startswith("/device-tree/cpus"):
        show_node(d27_nodes, p, "D27AP")

print("\n================ DISPLAY / TOUCH / BACKLIGHT / PANEL (V68AP) ================")
disp_kw = ("disp", "dcp", "touch", "mtp", "backlight", "panel", "alss", "clcd", "iomfb", "mipi", "edp", "dp", "lcd", "oled", "display", "screen", "cover", "fold", "hinge", "hall", "angle", "clamshell", "lid", "mesa", "bio", "pearl", "udc", "cam", "isp", "ane", "sep", "exclave", "sptm", "txm", "aop")
for p in sorted(v68_nodes.keys()):
    pl = p.lower()
    if any(k in pl for k in ("disp", "dcp", "touch", "mtp", "backlight", "panel", "fold", "hinge", "hall", "angle", "clamshell", "lid", "mesa", "bio", "pearl", "udc", "exclave", "sptm", "txm")):
        in_d27 = "COMMON" if p in d27_nodes else "V68_ONLY"
        props, ch = v68_nodes[p]
        comp = props.get("compatible", "")
        dt = props.get("device_type", "")
        print(f"  [{in_d27}] {p} | compatible={comp!r} | device_type={dt!r} | props={len(props)}")

# Save full diff JSON
diff_out = {
    "summary": {
        "v68ap_total_nodes": len(v68_nodes),
        "d27ap_total_nodes": len(d27_nodes),
        "common_nodes": len(common),
        "only_v68ap_nodes": len(only_v68),
        "only_d27ap_nodes": len(only_d27),
    },
    "v68ap_root": v68_nodes["/device-tree"][0],
    "d27ap_root": d27_nodes["/device-tree"][0],
    "only_v68ap_paths": only_v68,
    "only_d27ap_paths": only_d27,
}
(dt_dir / "v68ap-vs-d27ap-diff.json").write_text(
    json.dumps(diff_out, indent=2, ensure_ascii=False), encoding="utf-8"
)