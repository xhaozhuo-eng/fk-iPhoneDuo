// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"testing"
)

func TestV68GuestRegistry(t *testing.T) {
	old := activeProfile
	defer func() { activeProfile = old }()
	var err error
	activeProfile, err = loadProfile("v68ap-19,4")
	if err != nil {
		t.Fatal(err)
	}
	node := func(name string) *dtNode {
		return &dtNode{props: []dtProp{{name: "name", value: []byte(name)}}}
	}
	product := node("product")
	for _, key := range []string{"exclaves-enabled", "has-exclaves"} {
		product.props = append(product.props, dtProp{name: key, value: u32(1)})
	}
	io := node("arm-io")
	for _, name := range []string{"centauri", "baseband-pcie-leda", "wlan-idc", "wlan-heb", "dispsec"} {
		io.children = append(io.children, node(name))
	}
	root := buildRegistry(&dtNode{children: []*dtNode{product, io}})
	tree := root.children[1]
	for _, key := range []string{"exclaves-enabled", "has-exclaves"} {
		prop, _ := tree.children[0].props.get(key)
		v, ok := prop.(vData)
		if !ok || !bytes.Equal(v, u32(0)) {
			t.Fatalf("%s = %v", key, prop)
		}
	}
	kept := tree.children[1].children
	if len(kept) != 1 || kept[0].name != "dispsec" {
		t.Fatal("unexpected arm-io children")
	}
}
