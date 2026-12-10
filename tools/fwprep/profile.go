// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"os"
	"reflect"
	"strings"
)

//go:embed catalog.generated.json
var defaultProfileJSON []byte

type FirmwareProfile struct {
	SchemaVersion int    `json:"schemaVersion"`
	ID            string `json:"id"`
	Identity      struct {
		Product       string   `json:"product"`
		DeviceName    string   `json:"deviceName"`
		Board         string   `json:"board"`
		RegistryModel *string  `json:"registryModel"`
		Model         *string  `json:"model"`
		Compatible    []string `json:"compatible"`
	} `json:"identity"`
	Firmware struct {
		ProductVersion   string `json:"productVersion"`
		Build            string `json:"build"`
		IPSWURL          string `json:"ipswUrl"`
		IPSWFileName     string `json:"ipswFileName"`
		ArchiveSizeBytes int64  `json:"archiveSizeBytes"`
		Members          map[string]struct {
			Path              string `json:"path"`
			SizeBytes         int64  `json:"sizeBytes"`
			UncompressedBytes int64
		} `json:"members"`
		DyldCache struct {
			Prefix       string `json:"prefix"`
			BaseName     string `json:"baseName"`
			RelativePath string `json:"relativePath"`
		} `json:"dyldCache"`
		PatchSets []struct {
			Build   string `json:"build"`
			Image   string `json:"image"`
			Patches []struct {
				Offset      string   `json:"offset"`
				Expected    []string `json:"expected"`
				Replacement []string `json:"replacement"`
			} `json:"patches"`
		} `json:"patchSets"`
	} `json:"firmware"`
	Soc struct {
		ChipID  string `json:"chipId"`
		BoardID string `json:"boardId"`
		CPUType string `json:"cpuType"`
	} `json:"soc"`
	OS struct {
		KernelRelease string `json:"kernelRelease"`
		KernelBuild   string `json:"kernelBuild"`
		KernelDate    string `json:"kernelDate"`
		ReleaseArch   string `json:"releaseArch"`
		OSVersion     string `json:"osVersion"`
	} `json:"os"`
	RegistryOverrides struct {
		ProductZeroProps []string `json:"productZeroProps"`
		ExtraDropNodes   []string `json:"extraDropNodes"`
	} `json:"registryOverrides"`
	Display struct {
		Panels []struct {
			ID             string  `json:"id"`
			DeviceTreeNode string  `json:"deviceTreeNode"`
			WidthPx        int     `json:"widthPx"`
			HeightPx       int     `json:"heightPx"`
			PPI            int     `json:"ppi"`
			TouchInsetMM   float64 `json:"touchInsetMm"`
		} `json:"panels"`
		PrimaryPanel string `json:"primaryPanel"`
		InitialMode  *struct {
			WidthPx  int `json:"widthPx"`
			HeightPx int `json:"heightPx"`
		} `json:"initialMode"`
		Services []struct {
			DeviceTreeNode string `json:"deviceTreeNode"`
			Class          string `json:"class"`
		} `json:"services"`
	} `json:"display"`
}

var activeProfile *FirmwareProfile
var profilePath string

func loadProfile(path string) (*FirmwareProfile, error) {
	var catalog map[string]json.RawMessage
	if err := json.Unmarshal(defaultProfileJSON, &catalog); err != nil {
		return nil, err
	}
	if path == "" {
		path = "d27ap-14,7"
	}
	b, ok := catalog[path]
	if !ok && strings.HasSuffix(path, ".json") {
		raw, err := os.ReadFile(path)
		if err != nil {
			return nil, err
		}
		var id struct{ ID string }
		if err := json.Unmarshal(raw, &id); err != nil {
			return nil, err
		}
		// Only built-in profiles may select patch programs.
		var a, c any
		canonical, known := catalog[id.ID]
		if !known || json.Unmarshal(raw, &a) != nil || json.Unmarshal(canonical, &c) != nil || !reflect.DeepEqual(a, c) {
			return nil, fmt.Errorf("unknown or modified profile: %s", path)
		}
		b, ok = canonical, true
	}
	if !ok {
		return nil, fmt.Errorf("unknown profile: %s", path)
	}
	var p FirmwareProfile
	if err := json.Unmarshal(b, &p); err != nil {
		return nil, err
	}
	if p.SchemaVersion != 1 || p.ID == "" || p.Firmware.Build == "" || p.Firmware.DyldCache.BaseName == "" {
		return nil, fmt.Errorf("invalid or incomplete profile %s", path)
	}
	if p.Firmware.Members["system"].Path == "" || p.Firmware.Members["cryptex"].Path == "" || p.Firmware.Members["deviceTree"].Path == "" {
		return nil, fmt.Errorf("profile %s lacks required firmware members", path)
	}
	return &p, nil
}
