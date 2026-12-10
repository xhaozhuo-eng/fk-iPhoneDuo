#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# iPhone 18 Fold — One-Click Device Hardware & Fold Probe (Bash, W1-7)
set -u

SERIAL=""
OUT_DIR=""
MOCK_DIR=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    -s|--serial) SERIAL="$2"; shift 2 ;;
    -o|--out-dir) OUT_DIR="$2"; shift 2 ;;
    --mock-dir) MOCK_DIR="$2"; shift 2 ;;
    *) echo "Usage: $0 [-s SERIAL] [-o OUT_DIR] [--mock-dir DIR]"; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -z "$OUT_DIR" ]]; then
  if [[ -n "$MOCK_DIR" ]]; then
    OUT_DIR="$(dirname "$MOCK_DIR")/out-sh"
  else
    OUT_DIR="$SCRIPT_DIR/run-$(date +%Y%m%d-%H%M%S)"
  fi
fi
mkdir -p "$OUT_DIR"

if [[ -n "$MOCK_DIR" ]]; then
  [[ -d "$MOCK_DIR" ]] || { echo "[ERROR] Mock dir not found: $MOCK_DIR"; exit 2; }
  for k in cpuinfo uname props meminfo df vulkan dumpsys_display dumpsys_window device_config getenforce; do
    [[ -f "$MOCK_DIR/$k.txt" ]] && cp "$MOCK_DIR/$k.txt" "$OUT_DIR/raw-$k.txt" || : > "$OUT_DIR/raw-$k.txt"
  done
  MODE="mock"
else
  if ! command -v adb >/dev/null 2>&1; then
    echo "[NO_ADB] adb not found in PATH. Install platform-tools or pass --mock-dir."
    exit 0
  fi
  ONLINE=$(adb devices | awk 'NR>1 && $2=="device"{print $1}')
  if [[ -z "$ONLINE" ]]; then
    echo "[NO_DEVICE] No online ADB device detected. Connect Xiaomi 18 Fold or pass --mock-dir."
    exit 0
  fi
  ADB_CMD=(adb)
  [[ -n "$SERIAL" ]] && ADB_CMD+=(-s "$SERIAL")
  "${ADB_CMD[@]}" shell cat /proc/cpuinfo > "$OUT_DIR/raw-cpuinfo.txt" 2>&1
  "${ADB_CMD[@]}" shell uname -a > "$OUT_DIR/raw-uname.txt" 2>&1
  "${ADB_CMD[@]}" shell "getprop ro.product.model; getprop ro.build.version.release; getprop ro.soc.model" > "$OUT_DIR/raw-props.txt" 2>&1
  "${ADB_CMD[@]}" shell cat /proc/meminfo > "$OUT_DIR/raw-meminfo.txt" 2>&1
  "${ADB_CMD[@]}" shell df -k /data > "$OUT_DIR/raw-df.txt" 2>&1
  "${ADB_CMD[@]}" shell "cmd gpu vkjson 2>/dev/null || dumpsys SurfaceFlinger --vulkan 2>/dev/null || vulkaninfo 2>/dev/null" > "$OUT_DIR/raw-vulkan.txt" 2>&1
  "${ADB_CMD[@]}" shell dumpsys display > "$OUT_DIR/raw-dumpsys_display.txt" 2>&1
  "${ADB_CMD[@]}" shell dumpsys window displays > "$OUT_DIR/raw-dumpsys_window.txt" 2>&1
  "${ADB_CMD[@]}" shell device_config get activity_manager max_phantom_processes > "$OUT_DIR/raw-device_config.txt" 2>&1
  "${ADB_CMD[@]}" shell getenforce > "$OUT_DIR/raw-getenforce.txt" 2>&1
  MODE="adb"
fi

FEAT=$(grep -m1 '^Features' "$OUT_DIR/raw-cpuinfo.txt" | cut -d: -f2-)
has_feat() { grep -qw "$1" <<< "$FEAT" && echo "true" || echo "false"; }
HAS_CPA=$(has_feat cpa)
HAS_SME2=$(has_feat sme2)
HAS_PACA=$(has_feat paca)
HAS_FB_LOOP=$(grep -q "VK_EXT_attachment_feedback_loop_layout" "$OUT_DIR/raw-vulkan.txt" && echo "true" || echo "false")

cat > "$OUT_DIR/probe-summary.md" <<EOF
# Xiaomi 18 Fold Device Probe Summary ($MODE / bash)
- paca: $HAS_PACA | sme2: $HAS_SME2 | cpa: $HAS_CPA
- VK_EXT_attachment_feedback_loop_layout: $HAS_FB_LOOP
- Raw files saved under: $OUT_DIR
EOF
echo "[DONE] Mode=$MODE -> $OUT_DIR/probe-summary.md"