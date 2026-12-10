// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"archive/zip"
	"bytes"
	"encoding/binary"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func TestDefaultProfileIsD27AndHasFirmwareMembers(t *testing.T) {
	p, err := loadProfile("")
	if err != nil {
		t.Fatal(err)
	}
	if p.ID != "d27ap-14,7" || p.Firmware.Build != "24B156" || p.Display.InitialMode.WidthPx != 1170 || p.Display.InitialMode.HeightPx != 2532 {
		t.Fatalf("unexpected default profile: %+v", p)
	}
}

func TestV68ProfileHasX1CacheAndNoPatches(t *testing.T) {
	p, err := loadProfile(filepath.Join("..", "..", "profiles", "v68ap-19,4.json"))
	if err != nil {
		t.Fatal(err)
	}
	if p.ID != "v68ap-19,4" || p.Firmware.DyldCache.BaseName != "dyld_shared_cache_arm64e_x1" || len(p.Firmware.PatchSets) != 0 {
		t.Fatalf("unsafe V68 profile: %+v", p)
	}
}

func TestCacheNameMatchesArm64eX1AndSubcache(t *testing.T) {
	for _, name := range []string{"dyld_shared_cache_arm64e_x1", "dyld_shared_cache_arm64e_x1.01", "dyld_shared_cache_arm64e.02"} {
		if !cacheFileName.MatchString(name) {
			t.Errorf("not matched: %s", name)
		}
	}
}

func choose(t *testing.T, id string) *FirmwareProfile {
	t.Helper()
	p, e := loadProfile(id)
	if e != nil {
		t.Fatal(e)
	}
	old := activeProfile
	t.Cleanup(func() { activeProfile = old })
	activeProfile = p
	return p
}

func TestPatchPolicy(t *testing.T) {
	v := choose(t, "v68ap-19,4")
	if _, e := patchPlan(v); e == nil {
		t.Fatal("V68 accepted")
	}
	if !selectedCacheName("dyld_shared_cache_arm64e_x1.01") || selectedCacheName("dyld_shared_cache_arm64e.01") {
		t.Fatal("cache families mixed")
	}
	p := choose(t, "")
	if selectedCacheName("dyld_shared_cache_arm64e_x1") {
		t.Fatal("D27 accepted x1")
	}
	orig := p.Firmware.Build
	p.Firmware.Build = "unknown"
	if _, e := patchPlan(p); e == nil {
		t.Fatal("other build accepted")
	}
	p.Firmware.Build = orig
	p.Firmware.PatchSets[0].Patches[0].Expected = nil
	if _, e := patchPlan(p); e == nil {
		t.Fatal("missing original accepted")
	}
}

func TestActualSystemBuild(t *testing.T) {
	p := choose(t, "")
	f := filepath.Join(t.TempDir(), "SystemVersion.plist")
	for _, build := range []string{p.Firmware.Build, "OTHER"} {
		data := fmt.Sprintf("<plist version=\"1.0\"><dict><key>ProductBuildVersion</key><string>%s</string></dict></plist>", build)
		if e := os.WriteFile(f, []byte(data), 0600); e != nil {
			t.Fatal(e)
		}
		if (verifySystemBuild(f) == nil) != (build == p.Firmware.Build) {
			t.Fatalf("build %s", build)
		}
	}
}

func TestCachePreflight(t *testing.T) {
	p := choose(t, "")
	plan, e := patchPlan(p)
	if e != nil {
		t.Fatal(e)
	}
	for _, name := range []string{"original", "already-patched", "unexpected-word", "different-image", "missing-mapping", "truncated"} {
		t.Run(name, func(t *testing.T) {
			data := make([]byte, 0x400)
			u := binary.LittleEndian
			copy(data, "dyld_v1  arm64e")
			u.PutUint64(data[0x88:], 0xc0)
			u.PutUint64(data[0x90:], 1)
			u.PutUint64(data[0xd0:], plan[0].addr)
			u.PutUint32(data[0xd8:], uint32(plan[len(plan)-1].addr-plan[0].addr)+32)
			u.PutUint32(data[0xdc:], 0x220)
			imageName := "/System/Library/Frameworks/QuartzCore.framework/QuartzCore"
			if name == "different-image" {
				imageName = "/Another.framework/Another"
			}
			copy(data[0x220:], imageName)
			u.PutUint32(data[16:], 0x160)
			u.PutUint32(data[20:], uint32(len(plan)))
			for j, site := range plan {
				m := data[0x160+j*32:]
				source := 0x300 + 32*j
				u.PutUint64(m, site.addr)
				u.PutUint64(m[8:], uint64(len(site.words)*4))
				u.PutUint64(m[16:], uint64(source))
				for k, w := range site.expect {
					if name == "already-patched" {
						w = site.words[k]
					}
					u.PutUint32(data[source+k*4:], w)
				}
			}
			if name == "unexpected-word" {
				data[0x300] ^= 1
			}
			if name == "missing-mapping" {
				u.PutUint32(data[20:], 1)
			}
			if name == "truncated" {
				data = data[:200]
			}
			dir := t.TempDir()
			file := filepath.Join(dir, p.Firmware.DyldCache.BaseName)
			if e := os.WriteFile(file, data, 0600); e != nil {
				t.Fatal(e)
			}
			err := verifyCache(dir)
			want := name == "original" || name == "already-patched"
			if (err == nil) != want {
				t.Fatalf("want success %v, got %v", want, err)
			}
			after, e := os.ReadFile(file)
			if e != nil || !bytes.Equal(data, after) {
				t.Fatal("preflight changed input")
			}
		})
	}
}

func TestLocalArchive(t *testing.T) {
	for _, mode := range []string{"valid", "duplicate", "missing", "wrong-size", "wrong-archive-size", "compressed-image"} {
		t.Run(mode, func(t *testing.T) {
			p := choose(t, "")
			var b bytes.Buffer
			w := zip.NewWriter(&b)
			for _, role := range []string{"system", "cryptex", "deviceTree", "deviceTree"} {
				m := p.Firmware.Members[role]
				if role == "deviceTree" && (mode == "missing" || (m.UncompressedBytes == 1 && mode != "duplicate")) {
					continue
				}
				method := uint16(zip.Store)
				if role == "deviceTree" || mode == "compressed-image" {
					method = zip.Deflate
				}
				z, e := w.CreateHeader(&zip.FileHeader{Name: m.Path, Method: method})
				if e != nil {
					t.Fatal(e)
				}
				if _, e = z.Write([]byte(role)); e != nil {
					t.Fatal(e)
				}
				m.UncompressedBytes = 1
				p.Firmware.Members[role] = m
			}
			if e := w.Close(); e != nil {
				t.Fatal(e)
			}
			zr, e := zip.NewReader(bytes.NewReader(b.Bytes()), int64(b.Len()))
			if e != nil {
				t.Fatal(e)
			}
			for role, m := range p.Firmware.Members {
				for _, f := range zr.File {
					if f.Name == m.Path {
						m.SizeBytes = int64(f.CompressedSize64)
						m.UncompressedBytes = int64(f.UncompressedSize64)
						if mode == "wrong-size" {
							m.SizeBytes++
						}
						p.Firmware.Members[role] = m
					}
				}
			}
			p.Firmware.ArchiveSizeBytes = int64(b.Len())
			if mode == "wrong-archive-size" {
				p.Firmware.ArchiveSizeBytes++
			}
			file := filepath.Join(t.TempDir(), "tiny.ipsw")
			if e := os.WriteFile(file, b.Bytes(), 0600); e != nil {
				t.Fatal(e)
			}
			a, e := openLocal(file, p)
			if (e == nil) != (mode == "valid") {
				t.Fatalf("open: %v", e)
			}
			if e == nil {
				defer a.source.Close()
				tree, e := a.tree()
				if e != nil || string(tree) != "deviceTree" {
					t.Fatalf("tree: %s %v", tree, e)
				}
			}
		})
	}
}

func TestV68CatalogSelection(t *testing.T) {
	p := choose(t, "v68ap-19,4")
	if p.Identity.Product != "iPhone19,4" || p.Identity.Board != "V68AP" ||
		p.Soc.ChipID != "0x8160" || p.Soc.BoardID != "0x0E" || p.Firmware.Build != "24B91034" ||
		p.Firmware.Members["deviceTree"].Path != "Firmware/all_flash/DeviceTree.v68ap.im4p" {
		t.Fatalf("unexpected V68 identity or restore member: %+v", p)
	}
	if p.Display.PrimaryPanel != "cover" || len(p.Display.Panels) != 2 {
		t.Fatalf("unexpected V68 panel list: %+v", p.Display)
	}
	for i, want := range []struct {
		id, node           string
		width, height, ppi int
	}{
		{"cover", "disp0", 1398, 2034, 460}, {"inner", "dispsec", 1878, 2670, 430},
	} {
		got := p.Display.Panels[i]
		if got.ID != want.id || got.DeviceTreeNode != want.node || got.WidthPx != want.width ||
			got.HeightPx != want.height || got.PPI != want.ppi {
			t.Errorf("panel %d = %+v, want %+v", i, got, want)
		}
	}
}
