#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later

# Builds tools/fwprep (Go, with cgo for LZFSE), which prepares the firmware: the Android
# program (build/android/fwprep: the app's libfwprep.so, and what scripts/prepare-data.sh
# runs on the device) and this machine's (build/host/fwprep: the cache and the registry).
#   scripts/build-fwprep.sh [android|host]   (both by default)
set -e
cd "$(dirname "$0")/.."
command -v go >/dev/null || { echo "build-fwprep.sh: needs Go (tools/fwprep/go.mod)" >&2; exit 1; }
ROOT="$(pwd)/${IDROID_NATIVE_BUILD:-build}"
mkdir -p "$ROOT/android" "$ROOT/host"
# lzfse's headers warn under clang; the warnings are not ours.
quiet() { grep -v -e "__packed" -e "cdefs.h" -e "^# github.com/blacktop/lzfse-cgo" || true; }
if [ "${1:-android}" = android ]; then
  SDK="${ANDROID_HOME:-$HOME/dev/env/android-sdk}"
  NDK="${ANDROID_NDK:-$SDK/ndk/29.0.14206865}"
  CC="${CC:-$NDK/toolchains/llvm/prebuilt/$(ls "$NDK/toolchains/llvm/prebuilt" | head -1)/bin/aarch64-linux-android29-clang}"
  if [ -f "$CC.cmd" ]; then CC="$CC.cmd"; fi
  if command -v cygpath >/dev/null; then CC=$(cygpath -am "$CC"); fi
  rm -f "$ROOT/android/fwprep"
  (cd tools/fwprep && CGO_ENABLED=1 GOOS=android GOARCH=arm64 CC="$CC" go build -trimpath -ldflags="-s -w" \
    -o "$ROOT/android/fwprep" . 2>&1 | quiet)
  [ -f "$ROOT/android/fwprep" ] || { echo "build-fwprep.sh: the Android build failed" >&2; exit 1; }
fi
if [ "${1:-host}" = host ]; then
  rm -f "$ROOT/host/fwprep"
  (cd tools/fwprep && CGO_ENABLED=1 go build -trimpath -o "$ROOT/host/fwprep" . 2>&1 | quiet)
  [ -f "$ROOT/host/fwprep" ] || { echo "build-fwprep.sh: the host build failed" >&2; exit 1; }
fi
