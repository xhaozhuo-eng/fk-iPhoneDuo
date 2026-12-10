"""Prevent mixing a stale kernel or fwprep catalog with the assets being packaged."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
profiles = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (root / "profiles").glob("*.json")}
chosen = profiles[sys.argv[1]]
if not chosen["firmware"]["patchSets"] or not chosen["display"]["initialMode"]:
    sys.exit("profile is not bootable: missing verified patches or display")
if profiles != json.loads((root / "tools/fwprep/catalog.generated.json").read_text(encoding="utf-8")):
    sys.exit("fwprep catalog is stale: regenerate profiles")
digest = hashlib.sha256(json.dumps(chosen,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
if digest.encode() not in Path(sys.argv[2]).read_bytes():
    sys.exit("kernel/profile digest mismatch: rebuild ikernel before packaging")
