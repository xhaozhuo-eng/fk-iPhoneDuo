// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"archive/zip"
	"fmt"
	"io"
	"os"
)

type localArchive struct {
	source  *os.File
	members map[string]*zip.File
}

func openLocal(path string, p *FirmwareProfile) (*localArchive, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	st, err := f.Stat()
	if err != nil {
		f.Close()
		return nil, err
	}
	if st.Size() != p.Firmware.ArchiveSizeBytes {
		f.Close()
		return nil, fmt.Errorf("IPSW size does not match %s", p.ID)
	}
	z, err := zip.NewReader(f, st.Size())
	if err != nil {
		f.Close()
		return nil, err
	}
	a := &localArchive{source: f, members: make(map[string]*zip.File)}
	for _, role := range []string{"system", "cryptex", "deviceTree"} {
		want := p.Firmware.Members[role]
		for _, m := range z.File {
			if m.Name != want.Path {
				continue
			}
			if a.members[role] != nil || m.CompressedSize64 != uint64(want.SizeBytes) ||
				(want.UncompressedBytes > 0 && m.UncompressedSize64 != uint64(want.UncompressedBytes)) ||
				(role != "deviceTree" && (m.Method != zip.Store || m.UncompressedSize64 != m.CompressedSize64)) ||
				(role == "deviceTree" && (m.UncompressedSize64 > 16<<20 || (m.Method != zip.Store && m.Method != zip.Deflate))) {
				f.Close()
				return nil, fmt.Errorf("invalid or duplicate IPSW member: %s", want.Path)
			}
			a.members[role] = m
		}
		if a.members[role] == nil {
			f.Close()
			return nil, fmt.Errorf("IPSW lacks %s", want.Path)
		}
	}
	return a, nil
}
func (a *localArchive) tree() ([]byte, error) {
	r, err := a.members["deviceTree"].Open()
	if err != nil {
		return nil, err
	}
	defer r.Close()
	b, err := io.ReadAll(io.LimitReader(r, (16<<20)+1))
	if err == nil && (len(b) > 16<<20 || uint64(len(b)) != a.members["deviceTree"].UncompressedSize64) {
		return nil, fmt.Errorf("invalid device tree length")
	}
	return b, err
}
