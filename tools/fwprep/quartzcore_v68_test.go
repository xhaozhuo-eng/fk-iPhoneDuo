// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"encoding/json"
	"os"
	"testing"
)

// Exercise the production plan and preflight on an opt-in local cache without
// making the candidate an installable profile or opening firmware for writing.
func TestV68QuartzCoreCandidate(t *testing.T) {
	p := choose(t, "v68ap-19,4")
	data, err := os.ReadFile("testdata/quartzcore-24B91034.json")
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal([]byte("["+string(data)+"]"), &p.Firmware.PatchSets); err != nil {
		t.Fatal(err)
	}
	plan, err := patchPlan(p)
	if err != nil {
		t.Fatal(err)
	}
	if len(plan) != 2 || len(plan[0].words) != 2 || len(plan[1].words) != 3 {
		t.Fatal("unexpected plan shape")
	}
	const btiC = 0xd503245f
	branch := plan[0].words[1]
	if plan[0].words[0] != btiC || branch>>26 != 5 {
		t.Fatal("expected a call landing pad and tail branch")
	}
	delta := int64(int32(branch<<6) >> 4)
	if int64(plan[0].addr+4)+delta != 0x1845f3bcc {
		t.Fatal("branch misses Server::sw_renderer")
	}
	words := plan[1].words
	if words[0] != btiC || words[1] != 0xd2800000 || words[2] != 0xd65f03c0 {
		t.Fatal("Metal factory must return null")
	}
	t.Run("local_cache", func(t *testing.T) {
		dir := os.Getenv("IDROID_V68_TEST_CACHE")
		if dir == "" {
			t.Skip("set IDROID_V68_TEST_CACHE to the unmodified x1 cache directory")
		}
		if err := verifyCache(dir); err != nil {
			t.Fatal(err)
		}
		// Check the actual branch landing site as well as the patched entry.
		// Equal expected/replacement words make this a read-only assertion.
		prologue := []uint32{0xdac1a7fe, 0xd10103ff, 0xa90157f6}
		target := codePatch{addr: uint64(int64(plan[0].addr+4) + delta), expect: prologue, words: prologue}
		if err := verifyPatchWords(dir, []codePatch{target}); err != nil {
			t.Fatalf("software renderer landing site: %v", err)
		}
	})
}
