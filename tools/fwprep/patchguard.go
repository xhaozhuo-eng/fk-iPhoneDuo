// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"github.com/blacktop/go-plist"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
)

type codePatch struct {
	addr          uint64
	expect, words []uint32
}

func patchPlan(p *FirmwareProfile) ([]codePatch, error) {
	if p == nil {
		return nil, fmt.Errorf("no device profile")
	}
	var out []codePatch
	for _, set := range p.Firmware.PatchSets {
		if set.Build != p.Firmware.Build || set.Image != "QuartzCore" {
			return nil, fmt.Errorf("patch build/image mismatch")
		}
		for _, slot := range set.Patches {
			addr, err := strconv.ParseUint(slot.Offset, 0, 64)
			if err != nil {
				return nil, err
			}
			if len(slot.Expected) == 0 || len(slot.Expected) != len(slot.Replacement) {
				return nil, fmt.Errorf("patch lacks verified originals")
			}
			e := codePatch{addr: addr}
			for i, x := range slot.Expected {
				a, err := strconv.ParseUint(x, 0, 32)
				if err != nil {
					return nil, err
				}
				b, err := strconv.ParseUint(slot.Replacement[i], 0, 32)
				if err != nil {
					return nil, err
				}
				e.expect = append(e.expect, uint32(a))
				e.words = append(e.words, uint32(b))
			}
			out = append(out, e)
		}
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("%s: no verified QuartzCore patches for %s", p.ID, p.Firmware.Build)
	}
	return out, nil
}
func findSystemVersion(dir string) string {
	dir, _ = filepath.Abs(dir)
	for {
		p := filepath.Join(dir, "System/Library/CoreServices/SystemVersion.plist")
		if _, err := os.Stat(p); err == nil {
			return p
		}
		up := filepath.Dir(dir)
		if up == dir {
			return ""
		}
		dir = up
	}
}
func verifySystemBuild(file string) error {
	if file == "" {
		return fmt.Errorf("cannot identify cache build: supply -system-version PATH to its SystemVersion.plist")
	}
	b, e := os.ReadFile(file)
	if e != nil {
		return e
	}
	var sv struct{ ProductBuildVersion string }
	if _, e = plist.Unmarshal(b, &sv); e != nil {
		return e
	}
	if sv.ProductBuildVersion != activeProfile.Firmware.Build {
		return fmt.Errorf("actual build %q != profile %q", sv.ProductBuildVersion, activeProfile.Firmware.Build)
	}
	return nil
}

// dyld_cache_image_text_info identifies each image's executable address interval.
func verifyCache(dir string) error {
	plan, e := patchPlan(activeProfile)
	if e != nil {
		return e
	}
	base := activeProfile.Firmware.DyldCache.BaseName
	f, e := os.Open(filepath.Join(dir, base))
	if e != nil {
		return e
	}
	defer f.Close()
	st, e := f.Stat()
	if e != nil {
		return e
	}
	var hdr [0x98]byte
	if _, e = f.ReadAt(hdr[:], 0); e != nil {
		return e
	}
	if !bytes.HasPrefix(hdr[:16], []byte("dyld_v1")) {
		return fmt.Errorf("bad cache header")
	}
	u := binary.LittleEndian
	off, count := u.Uint64(hdr[0x88:]), u.Uint64(hdr[0x90:])
	if off > uint64(st.Size()) || count > 65536 || count > (uint64(st.Size())-off)/32 {
		return fmt.Errorf("invalid image text table")
	}
	for i := uint64(0); i < count; i++ {
		var row [32]byte
		if _, e = f.ReadAt(row[:], int64(off+i*32)); e != nil {
			return e
		}
		addr, size := u.Uint64(row[16:]), uint64(u.Uint32(row[24:]))
		covers := true
		for _, p := range plan {
			if p.addr < addr || p.addr-addr >= size || uint64(4*len(p.words)) > size-(p.addr-addr) {
				covers = false
				break
			}
		}
		if !covers {
			continue
		}
		var path [256]byte
		n, e := f.ReadAt(path[:], int64(u.Uint32(row[28:])))
		if e != nil && e != io.EOF {
			return e
		}
		end := bytes.IndexByte(path[:n], 0)
		if end < 0 || string(path[:end]) != "/System/Library/Frameworks/QuartzCore.framework/QuartzCore" {
			continue
		}
		return verifyPatchWords(dir, plan)
	}
	return fmt.Errorf("QuartzCore image does not contain all profile patch sites")
}

// Check every original/replacement before the first writable mmap or cache cleanup.
func verifyPatchWords(dir string, plan []codePatch) error {
	paths, e := filepath.Glob(filepath.Join(dir, activeProfile.Firmware.DyldCache.BaseName+"*"))
	if e != nil {
		return e
	}
	seen := make([]int, len(plan))
	for _, path := range paths {
		if !selectedCacheName(filepath.Base(path)) {
			continue
		}
		e = func() error {
			f, e := os.Open(path)
			if e != nil {
				return e
			}
			defer f.Close()
			var h [32]byte
			if _, e = f.ReadAt(h[:], 0); e != nil {
				return e
			}
			u := binary.LittleEndian
			off, n := u.Uint32(h[16:]), u.Uint32(h[20:])
			if !bytes.HasPrefix(h[:16], []byte("dyld_v1")) {
				return fmt.Errorf("bad cache fragment header")
			}
			stat, e := f.Stat()
			if e != nil {
				return e
			}
			if n > 4096 || uint64(off)+uint64(n)*32 > uint64(stat.Size()) {
				return fmt.Errorf("invalid mapping count")
			}
			for i := uint32(0); i < n; i++ {
				var m [32]byte
				if _, e = f.ReadAt(m[:], int64(off)+int64(i)*32); e != nil {
					return e
				}
				addr, size, fileoff := u.Uint64(m[:]), u.Uint64(m[8:]), u.Uint64(m[16:])
				if fileoff > uint64(stat.Size()) || size > uint64(stat.Size())-fileoff {
					return fmt.Errorf("mapping extends beyond file")
				}
				for j, p := range plan {
					if p.addr < addr || p.addr-addr >= size {
						continue
					}
					delta := p.addr - addr
					if uint64(len(p.words)*4) > size-delta {
						return fmt.Errorf("patch crosses mapping")
					}
					b := make([]byte, len(p.words)*4)
					if _, e = f.ReadAt(b, int64(fileoff+delta)); e != nil {
						return e
					}
					orig, patched := true, true
					for k, w := range p.words {
						orig = orig && u.Uint32(b[k*4:]) == p.expect[k]
						patched = patched && u.Uint32(b[k*4:]) == w
					}
					if !orig && !patched {
						return fmt.Errorf("unexpected QuartzCore words at %#x", p.addr)
					}
					seen[j]++
				}
			}
			return nil
		}()
		if e != nil {
			return e
		}
	}
	for _, n := range seen {
		if n != 1 {
			return fmt.Errorf("unmapped or duplicate patch site")
		}
	}
	return nil
}

var cacheFileName = regexp.MustCompile(`^dyld_shared_cache_arm64e(_x1)?(\.[0-9]+(\.dyld[a-z]+)?)?$`)

func selectedCacheName(n string) bool {
	base := activeProfile.Firmware.DyldCache.BaseName
	return (n == base || strings.HasPrefix(n, base+".")) && cacheFileName.MatchString(n)
}
