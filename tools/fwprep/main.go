// SPDX-License-Identifier: GPL-3.0-or-later

// fwprep prepares the iOS firmware for iDroid: from the IPSW's members the app downloaded
// (app/src/.../FirmwareDownload.java) to the root ikernel boots. It is the one place each
// step is done, on the device and on a computer alike:
//
//	fwprep install -firmware DIR -root DIR -ikernel PATH   all of it (what the app runs)
//	fwprep cache [-from SRC | -patch-only] DIR               the shared cache (cache.go)
//	fwprep registry DEVICETREE OUT.bin                       the IOKit registry (registry.go)
//	fwprep data -root DIR -ikernel PATH [-lockscreen]        the Data volume's restore leftovers
//	                                                         (data.go; scripts/prepare-data.sh)
//	fwprep job -root DIR                                      iDroid's own daemons into launchd's
//	                                                         job cache (launchd.go)
//	fwprep ls IMAGE.aea [PATH], extract, decrypt              looking into the images
//
// Progress goes to stdout, one line at a time, for the app to show:
//
//	step NAME          a step begins
//	progress N TOTAL   how far it is, in the step's own units
package main

import (
	"fmt"
	"os"
)

func main() {
	args := os.Args[1:]
	if len(args) >= 2 && args[0] == "--profile" {
		profilePath = args[1]
		args = args[2:]
	}
	if len(args) < 1 {
		usage()
	}
	var err error
	activeProfile, err = loadProfile(profilePath)
	if err != nil {
		fmt.Fprintln(os.Stderr, "fwprep:", err)
		os.Exit(2)
	}
	switch args[0] {
	case "install":
		err = install(args[1:])
	case "ls":
		err = ls(args[1:])
	case "extract":
		err = extractCmd(args[1:])
	case "cache":
		err = cacheCmd(args[1:])
	case "registry":
		err = registryCmd(args[1:])
	case "data":
		err = dataCmd(args[1:])
	case "decrypt":
		err = decryptCmd(args[1:])
	case "job":
		err = jobCmd(args[1:])
	default:
		usage()
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, "fwprep:", err)
		fmt.Println("error", err)
		os.Exit(1)
	}
}

func usage() {
	fmt.Fprintln(os.Stderr, `usage: fwprep [--profile ID|JSON] COMMAND
       fwprep install (-firmware DIR | -ipsw PATH) -root DIR -ikernel PATH
       fwprep ls IMAGE [PATH]
       fwprep extract IMAGE DEST [PATH]
       fwprep decrypt IMAGE.aea OUT
       fwprep cache [-from SRC | -patch-only] [-system-version PLIST] DIR
       fwprep registry DEVICETREE OUT.bin
       fwprep data -root DIR -ikernel PATH [-lockscreen]
       fwprep job -root DIR`)
	os.Exit(2)
}
